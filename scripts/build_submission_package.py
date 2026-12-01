"""Build a TrustLens competition submission package from canonical cases."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import ValidationError

# 兼容 README 中直接执行 scripts/*.py 的命令。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.demo.image_release import ReleaseImageError, inspect_release_image
from src.schemas import Case, DatasetManifest

SAFE_SAMPLE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
ALLOWED_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
FIXED_ZIP_TIMESTAMP = (2026, 1, 1, 0, 0, 0)
DEFAULT_APPROVED_LICENSES = {"team_authorized", "team_owned"}
EMAIL_PATTERN = re.compile(r"(?i)(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CHINA_MOBILE_PATTERN = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
CHINA_ID_PATTERN = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
ABSOLUTE_SOURCE_PATTERN = re.compile(r"(?i)(?:^|\s)(?:[A-Z]:[\\/]|file://)")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert canonical TrustLens cases to the suggested submission ZIP."
    )
    parser.add_argument("dataset_root", type=Path)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--zip-path", type=Path, required=True)
    parser.add_argument(
        "--approved-license",
        action="append",
        default=[],
        help="additional exact license_or_permission value approved for this package",
    )
    return parser.parse_args()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    f"manifest line {line_number} is invalid JSON: {exc.msg}"
                ) from exc
            if not isinstance(record, dict):
                raise TypeError(f"manifest line {line_number} must be an object")
            records.append(record)
    if not records:
        raise ValueError("manifest contains no records")
    return records


def resolve_safe_path(root: Path, relative_value: str) -> Path:
    normalized = relative_value.replace("\\", "/")
    relative_path = PurePosixPath(normalized)
    if relative_path.is_absolute() or ".." in relative_path.parts or ":" in normalized:
        raise ValueError(f"unsafe relative path: {relative_value}")

    resolved_root = root.resolve()
    resolved_path = (root / Path(normalized)).resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(f"path escapes allowed root: {relative_value}") from exc
    return resolved_path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_image_file(path: Path, sample_id: str, image_id: str) -> None:
    try:
        inspect_release_image(path.read_bytes(), path.suffix)
    except (OSError, ReleaseImageError) as exc:
        raise ValueError(
            f"INPUT_IMAGE_INVALID: {sample_id} image {image_id} cannot be safely decoded"
        ) from exc


def format_schema_error(object_name: str, exc: ValidationError) -> str:
    details = []
    for item in exc.errors(include_url=False):
        location = ".".join(str(part) for part in item["loc"])
        details.append(f"{location}: {item['msg']}")
    return f"{object_name}: invalid schema: {'; '.join(details)}"


def load_case(dataset_root: Path, record: dict[str, Any]) -> tuple[Path, Case]:
    case_path = resolve_safe_path(dataset_root, str(record["case_path"]))
    if not case_path.is_file():
        raise ValueError(
            f"{record['sample_id']}: case file not found: {record['case_path']}"
        )
    try:
        case_data = json.loads(case_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{record['sample_id']}: invalid case JSON: {exc.msg}"
        ) from exc
    if not isinstance(case_data, dict):
        raise TypeError(f"{record['sample_id']}: case JSON must be an object")
    try:
        case = Case.model_validate(case_data)
    except ValidationError as exc:
        raise ValueError(format_schema_error(str(record["sample_id"]), exc)) from exc
    if case.case_id != record["sample_id"]:
        raise ValueError(f"{record['sample_id']}: case_id does not match manifest")
    return case_path, case


def render_readme(
    record: dict[str, Any], image_mapping: list[dict[str, str]], has_comments: bool
) -> str:
    forgery_types = record.get("forgery_type", [])
    forgery_steps = record.get("forgery_steps", [])
    lines = [
        f"sample_id: {record['sample_id']}",
        f"source_type: {record['source_type']}",
        f"source_or_generation: {record['source_url_or_generation_source']}",
        f"license_or_permission: {record['license_or_permission']}",
        f"ground_truth_label: {record['ground_truth_label']}",
        f"forgery_type: {json.dumps(forgery_types, ensure_ascii=False)}",
        f"forgery_steps: {json.dumps(forgery_steps, ensure_ascii=False)}",
        f"data_version: {record['data_version']}",
        f"comments_included: {str(has_comments).lower()}",
        "image_mapping:",
    ]
    for mapping in image_mapping:
        lines.append(
            f"- {mapping['output_name']} <- {mapping['source_path']} "
            f"(role={mapping['role']})"
        )
    lines.append("note: This directory follows the competition's suggested format.")
    return "\n".join(lines) + "\n"


def validate_submission_release_policy(
    record: dict[str, Any],
    case: Case,
    approved_licenses: set[str],
) -> None:
    """Reject unresolved permissions, local provenance paths, and obvious PII."""

    sample_id = str(record["sample_id"])
    permission = str(record["license_or_permission"])
    if permission not in approved_licenses:
        raise ValueError(
            f"RELEASE_PERMISSION_NOT_APPROVED: {sample_id} permission is not approved"
        )

    source = str(record["source_url_or_generation_source"])
    normalized_source = source.replace("\\", "/").lower()
    if (
        ABSOLUTE_SOURCE_PATTERN.search(source)
        or "private_intake/" in normalized_source
    ):
        raise ValueError(
            f"RELEASE_PROVENANCE_UNSAFE: {sample_id} contains a local/private source"
        )

    text_fields = [("post.content", case.post.content)]
    text_fields.extend(
        (f"comments[{index}].text", comment.text)
        for index, comment in enumerate(case.comments)
    )
    for field_name, text in text_fields:
        if (
            EMAIL_PATTERN.search(text)
            or CHINA_MOBILE_PATTERN.search(text)
            or CHINA_ID_PATTERN.search(text)
        ):
            raise ValueError(
                f"RELEASE_PRIVACY_FAILED: {sample_id} field {field_name} "
                "contains email, mobile, or national ID shaped text"
            )


def copy_case_to_submission(
    dataset_root: Path,
    record: dict[str, Any],
    test_dataset_root: Path,
    approved_licenses: set[str],
) -> dict[str, tuple[str, str]]:
    sample_id = str(record.get("sample_id", "<missing>"))
    if not SAFE_SAMPLE_ID.fullmatch(sample_id):
        raise ValueError(f"unsafe sample_id: {sample_id}")

    case_path, case = load_case(dataset_root, record)
    validate_submission_release_policy(record, case, approved_licenses)
    content = case.post.content
    images = case.post.images
    comments = case.comments

    sample_dir = test_dataset_root / sample_id
    sample_dir.mkdir(parents=False, exist_ok=False)
    (sample_dir / "content.txt").write_text(content + "\n", encoding="utf-8")

    image_mapping: list[dict[str, str]] = []
    expected_image_hashes: dict[str, tuple[str, str]] = {}
    for image_index, image in enumerate(images, start=1):
        source_path = resolve_safe_path(case_path.parent, image.path)
        if not source_path.is_file():
            raise ValueError(f"{sample_id}: image not found: {image.path}")
        suffix = source_path.suffix.lower()
        if suffix not in ALLOWED_IMAGE_SUFFIXES:
            raise ValueError(f"{sample_id}: unsupported image type: {suffix}")
        actual_sha256 = sha256_file(source_path)
        if actual_sha256 != image.sha256:
            raise ValueError(
                f"INPUT_HASH_MISMATCH: {sample_id} image {image.image_id} "
                f"expected {image.sha256}, got {actual_sha256}"
            )
        verify_image_file(source_path, sample_id, image.image_id)
        output_name = f"image_{image_index}{suffix}"
        output_path = sample_dir / output_name
        shutil.copyfile(source_path, output_path)
        copied_sha256 = sha256_file(output_path)
        if copied_sha256 != image.sha256:
            raise ValueError(
                f"INPUT_HASH_MISMATCH: {sample_id} image {image.image_id} "
                f"expected {image.sha256}, got {copied_sha256} after copy"
            )
        verify_image_file(output_path, sample_id, image.image_id)
        image_mapping.append(
            {
                "output_name": output_name,
                "source_path": image.path,
                "role": image.role,
            }
        )
        expected_image_hashes[f"{sample_id}/{output_name}"] = (
            image.image_id,
            image.sha256,
        )

    if comments:
        (sample_dir / "comments.json").write_text(
            json.dumps(
                [comment.model_dump(mode="json") for comment in comments],
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    (sample_dir / "README.txt").write_text(
        render_readme(record, image_mapping, bool(comments)),
        encoding="utf-8",
    )
    return expected_image_hashes


def write_submission_manifest(test_dataset_root: Path) -> list[dict[str, Any]]:
    output_path = test_dataset_root / "submission_manifest.jsonl"
    records: list[dict[str, Any]] = []
    for path in sorted(test_dataset_root.rglob("*")):
        if not path.is_file() or path == output_path:
            continue
        relative_path = path.relative_to(test_dataset_root).as_posix()
        record = {
            "path": relative_path,
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
        records.append(record)
    output_path.write_text(
        "\n".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True) for record in records
        )
        + "\n",
        encoding="utf-8",
    )
    return records


def write_deterministic_zip(output_dir: Path, zip_path: Path) -> list[str]:
    written_names: list[str] = []
    with zipfile.ZipFile(zip_path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(output_dir.rglob("*")):
            if not path.is_file():
                continue
            archive_name = path.relative_to(output_dir).as_posix()
            info = zipfile.ZipInfo(archive_name, date_time=FIXED_ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
            written_names.append(archive_name)
    return written_names


def validate_zip(
    zip_path: Path,
    expected_names: list[str],
    expected_manifest_records: list[dict[str, Any]],
    expected_image_hashes: dict[str, tuple[str, str]],
) -> None:
    with zipfile.ZipFile(zip_path, "r") as archive:
        actual_names = archive.namelist()
        if archive.testzip() is not None:
            raise ValueError("generated ZIP contains a corrupt entry")
        if actual_names != expected_names:
            raise ValueError("generated ZIP file list differs from source directory")
        for name in actual_names:
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"generated ZIP contains an unsafe path: {name}")

        manifest_name = "test_dataset/submission_manifest.jsonl"
        try:
            archived_manifest = [
                json.loads(line)
                for line in archive.read(manifest_name).decode("utf-8").splitlines()
                if line.strip()
            ]
        except (KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("generated ZIP contains an invalid manifest") from exc
        if archived_manifest != expected_manifest_records:
            raise ValueError("DATA_INTEGRITY: generated ZIP manifest was modified")

        manifest_paths = [str(record["path"]) for record in expected_manifest_records]
        declared_names = {f"test_dataset/{path}" for path in manifest_paths}
        archived_payload_names = set(actual_names) - {manifest_name}
        if (
            len(manifest_paths) != len(declared_names)
            or declared_names != archived_payload_names
        ):
            raise ValueError(
                "DATA_INTEGRITY: generated ZIP manifest file list "
                "does not match archive entries"
            )

        for record in expected_manifest_records:
            relative_path = str(record["path"])
            archive_name = f"test_dataset/{relative_path}"
            payload = archive.read(archive_name)
            actual_size = len(payload)
            actual_sha256 = hashlib.sha256(payload).hexdigest()
            if actual_size != record["size_bytes"] or actual_sha256 != record["sha256"]:
                image_details = expected_image_hashes.get(relative_path)
                if image_details is not None:
                    image_id, _ = image_details
                    raise ValueError(
                        f"INPUT_HASH_MISMATCH: ZIP image {image_id} "
                        f"at {relative_path} differs from submission manifest"
                    )
                raise ValueError(
                    f"DATA_INTEGRITY: ZIP entry {relative_path} "
                    "differs from submission manifest"
                )

        for relative_path, (image_id, expected_sha256) in expected_image_hashes.items():
            payload = archive.read(f"test_dataset/{relative_path}")
            actual_sha256 = hashlib.sha256(payload).hexdigest()
            if actual_sha256 != expected_sha256:
                raise ValueError(
                    f"INPUT_HASH_MISMATCH: ZIP image {image_id} at {relative_path} "
                    f"expected {expected_sha256}, got {actual_sha256}"
                )


def build_submission_package(
    dataset_root: Path,
    manifest_path: Path,
    output_dir: Path,
    zip_path: Path,
    approved_licenses: set[str] | None = None,
) -> dict[str, Any]:
    dataset_root = dataset_root.resolve()
    manifest_path = manifest_path.resolve()
    output_dir = output_dir.resolve()
    zip_path = zip_path.resolve()
    if not dataset_root.is_dir():
        raise ValueError(f"dataset root not found: {dataset_root}")
    if not manifest_path.is_file():
        raise ValueError(f"manifest not found: {manifest_path}")
    if output_dir.exists():
        raise ValueError(f"output directory already exists: {output_dir}")
    if zip_path.exists():
        raise ValueError(f"ZIP already exists: {zip_path}")
    release_licenses = DEFAULT_APPROVED_LICENSES | set(approved_licenses or ())

    raw_records = load_jsonl(manifest_path)
    records: list[dict[str, Any]] = []
    for raw_record in raw_records:
        sample_id = str(raw_record.get("sample_id", "<missing>"))
        try:
            manifest = DatasetManifest.model_validate(raw_record)
        except ValidationError as exc:
            raise ValueError(format_schema_error(sample_id, exc)) from exc
        record = manifest.model_dump(mode="json")
        records.append(record)
    sample_ids = [str(record.get("sample_id", "<missing>")) for record in records]
    if len(sample_ids) != len(set(sample_ids)):
        raise ValueError("manifest contains duplicate sample_id values")

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".submission-build-", dir=output_dir.parent
    ) as temporary_dir:
        staging_dir = Path(temporary_dir) / "package"
        staging_zip = Path(temporary_dir) / "package.zip"
        test_dataset_root = staging_dir / "test_dataset"
        test_dataset_root.mkdir(parents=True)
        expected_image_hashes: dict[str, tuple[str, str]] = {}
        for record in records:
            expected_image_hashes.update(
                copy_case_to_submission(
                    dataset_root, record, test_dataset_root, release_licenses
                )
            )
        expected_manifest_records = write_submission_manifest(test_dataset_root)
        expected_names = write_deterministic_zip(staging_dir, staging_zip)
        validate_zip(
            staging_zip,
            expected_names,
            expected_manifest_records,
            expected_image_hashes,
        )
        try:
            with staging_zip.open("rb") as source, zip_path.open("xb") as destination:
                shutil.copyfileobj(source, destination, length=1024 * 1024)
            validate_zip(
                zip_path,
                expected_names,
                expected_manifest_records,
                expected_image_hashes,
            )
            staging_dir.replace(output_dir)
        except (OSError, ValueError, zipfile.BadZipFile):
            zip_path.unlink(missing_ok=True)
            raise
    return {
        "status": "passed",
        "sample_count": len(records),
        "file_count": len(expected_names),
        "output_dir": str(output_dir),
        "zip_path": str(zip_path),
        "zip_sha256": sha256_file(zip_path),
        "approved_licenses": sorted(release_licenses),
    }


def main() -> int:
    args = parse_args()
    try:
        report = build_submission_package(
            args.dataset_root,
            args.manifest,
            args.output_dir,
            args.zip_path,
            set(args.approved_license),
        )
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        print(
            json.dumps(
                {"status": "failed", "errors": [str(exc)]},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
