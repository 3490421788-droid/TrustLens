"""Validate TrustLens dataset manifests without mutating source data."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Any

from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

# 兼容 README 中直接执行 scripts/*.py 的命令。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.schemas import Case, DatasetManifest

PAIR_REQUIRED_FIELDS = {
    "pair_id",
    "baseline_image",
    "manipulated_image",
    "source_class",
    "baseline_role",
    "manipulated_role",
    "manipulation_type",
    "changed_regions",
    "mask_available",
    "risk_level",
}
ALLOWED_SPLITS = {"train", "validation", "test", "blind_test"}
GLOBAL_MASK_ANNOTATION_TYPE = "global_comparison_mask_v1"
GOLD_MASK_USES = frozenset({"pixel_iou", "pixel_f1", "training_gold_mask"})
FULL_MASK_FORBIDDEN_USES = GOLD_MASK_USES | {"qualitative_localization"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate a TrustLens JSONL dataset manifest."
    )
    parser.add_argument("dataset_root", type=Path)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help="Manifest path; defaults to <dataset_root>/manifest.jsonl or dataset_manifest.jsonl.",
    )
    parser.add_argument("--output", type=Path, default=None)
    return parser.parse_args()


def load_jsonl(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"line {line_number}: invalid JSON: {exc.msg}")
                continue
            if not isinstance(value, dict):
                errors.append(f"line {line_number}: record must be a JSON object")
                continue
            value["__line_number"] = line_number
            records.append(value)
    return records, errors


def is_safe_relative_path(value: str) -> bool:
    normalized = value.replace("\\", "/")
    path = PurePosixPath(normalized)
    return not path.is_absolute() and ".." not in path.parts and ":" not in normalized


def resolve_reference(dataset_root: Path, value: str) -> Path | None:
    if not is_safe_relative_path(value):
        return None
    resolved_root = dataset_root.resolve()
    resolved_path = (dataset_root / Path(value)).resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError:
        return None
    return resolved_path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_referenced_file(
    dataset_root: Path,
    value: str,
    record_id: str,
    field_name: str,
    errors: list[str],
) -> Path | None:
    resolved_path = resolve_reference(dataset_root, value)
    if resolved_path is None:
        errors.append(f"{record_id}: {field_name} is not a safe relative path: {value}")
        return None
    if not resolved_path.is_file():
        errors.append(f"{record_id}: missing file for {field_name}: {value}")
        return None
    return resolved_path


def validate_source_pairs(
    dataset_root: Path, records: list[dict[str, Any]]
) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    seen_ids: set[str] = set()
    seen_hashes: dict[str, str] = {}
    no_mask_count = 0
    label_fields = PAIR_REQUIRED_FIELDS - {"baseline_image", "manipulated_image"}

    for record in records:
        line_number = record["__line_number"]
        missing = PAIR_REQUIRED_FIELDS - record.keys()
        record_id = str(record.get("pair_id", f"line {line_number}"))
        if missing:
            errors.append(f"{record_id}: missing fields: {sorted(missing)}")
            continue
        if record_id in seen_ids:
            errors.append(f"{record_id}: duplicate pair_id")
        seen_ids.add(record_id)

        referenced_paths: dict[str, Path] = {}
        for field_name in ("baseline_image", "manipulated_image"):
            path = validate_referenced_file(
                dataset_root,
                str(record[field_name]),
                record_id,
                field_name,
                errors,
            )
            if path is None:
                continue
            referenced_paths[field_name] = path
            digest = sha256_file(path)
            previous = seen_hashes.get(digest)
            if previous is not None:
                warnings.append(
                    f"{record_id}: duplicate file content in {field_name}; first seen at {previous}"
                )
            else:
                seen_hashes[digest] = f"{record_id}/{field_name}"

        baseline_path = referenced_paths.get("baseline_image")
        if baseline_path is not None:
            label_path = baseline_path.parent / "label.json"
            if not label_path.is_file():
                errors.append(f"{record_id}: missing label.json beside pair images")
            else:
                try:
                    label = json.loads(label_path.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as exc:
                    errors.append(f"{record_id}: invalid label.json: {exc}")
                else:
                    for field_name in label_fields:
                        if label.get(field_name) != record.get(field_name):
                            errors.append(
                                f"{record_id}: label.json mismatch for {field_name}"
                            )

        if record["source_class"] == "fully_synthetic":
            warnings.append(
                f"{record_id}: baseline is fully synthetic; do not use for real-vs-AIGC claims"
            )
        if not bool(record["mask_available"]):
            no_mask_count += 1

    if no_mask_count:
        warnings.append(
            f"{no_mask_count}/{len(records)} pairs have no pixel mask; IoU/Pixel-F1 is unavailable"
        )

    stats = {
        "record_count": len(records),
        "unique_pair_count": len(seen_ids),
        "mask_available_count": len(records) - no_mask_count,
        "profile": "source_pairs",
    }
    return errors, warnings, stats


def format_schema_errors(record_id: str, exc: ValidationError) -> list[str]:
    errors: list[str] = []
    for item in exc.errors(include_url=False):
        location = ".".join(str(part) for part in item["loc"])
        errors.append(f"{record_id}: schema {location}: {item['msg']}")
    return errors


def load_complete_case(
    case_path: Path,
    manifest: DatasetManifest,
    errors: list[str],
) -> Case | None:
    try:
        raw_case = json.loads(case_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{manifest.sample_id}: invalid case JSON: {exc}")
        return None
    try:
        case = Case.model_validate(raw_case)
    except ValidationError as exc:
        errors.extend(format_schema_errors(manifest.sample_id, exc))
        return None
    if case.case_id != manifest.sample_id:
        errors.append(
            f"{manifest.sample_id}: case_id does not match manifest: {case.case_id}"
        )
    return case


def validate_annotation_metadata(
    *,
    case_path: Path,
    case: Case,
    manifest: DatasetManifest,
    mask_path: Path,
    mask_size: tuple[int, int],
    mask_extrema: tuple[int, int] | None,
    errors: list[str],
) -> None:
    """Bind mask capabilities to its actual bytes and declared Case target."""
    sample_id = manifest.sample_id
    try:
        relative_mask = mask_path.relative_to(case_path.parent)
    except ValueError:
        errors.append(f"{sample_id}: annotation mask must be inside the Case directory")
        return
    metadata_path = validate_referenced_file(
        case_path.parent,
        relative_mask.with_suffix(".meta.json").as_posix(),
        sample_id,
        "annotation metadata",
        errors,
    )
    if metadata_path is None:
        return
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        errors.append(f"{sample_id}: invalid annotation metadata: {exc}")
        return
    if not isinstance(metadata, dict):
        errors.append(f"{sample_id}: annotation metadata must be a JSON object")
        return

    expected = {
        "sample_id": sample_id,
        "mask_path": relative_mask.as_posix(),
        "mask_sha256": sha256_file(mask_path),
        "image_width": mask_size[0],
        "image_height": mask_size[1],
    }
    for field, value in expected.items():
        if metadata.get(field) != value:
            errors.append(f"{sample_id}: annotation metadata {field} mismatch")
    target = next(
        (
            image
            for image in case.post.images
            if image.image_id == metadata.get("target_image_id")
        ),
        None,
    )
    if target is None:
        errors.append(f"{sample_id}: annotation metadata target_image_id is unknown")
    elif metadata.get("target_image_sha256") != target.sha256:
        errors.append(f"{sample_id}: annotation metadata target_image_sha256 mismatch")

    annotation_type = metadata.get("annotation_type")
    if not isinstance(annotation_type, str) or not annotation_type.strip():
        errors.append(f"{sample_id}: annotation metadata annotation_type is missing")
    for field in ("suitable_for", "not_suitable_for"):
        values = metadata.get(field)
        if not isinstance(values, list) or not all(isinstance(x, str) for x in values):
            errors.append(
                f"{sample_id}: annotation metadata {field} must be a string list"
            )
            return
    suitable_for = set(metadata["suitable_for"])
    not_suitable_for = set(metadata["not_suitable_for"])
    if suitable_for & not_suitable_for:
        errors.append(f"{sample_id}: annotation metadata has conflicting mask uses")

    is_full_mask = mask_extrema is not None and mask_extrema[0] > 0
    if is_full_mask and annotation_type != GLOBAL_MASK_ANNOTATION_TYPE:
        errors.append(
            f"{sample_id}: full mask requires annotation_type={GLOBAL_MASK_ANNOTATION_TYPE}"
        )
    forbidden = (
        FULL_MASK_FORBIDDEN_USES
        if is_full_mask or annotation_type == GLOBAL_MASK_ANNOTATION_TYPE
        else GOLD_MASK_USES
        if annotation_type == "weak_polygon_v1"
        else frozenset()
    )
    if suitable_for & forbidden:
        errors.append(
            f"{sample_id}: mask suitable_for enables forbidden uses: "
            f"{sorted(suitable_for & forbidden)}"
        )
    if forbidden - not_suitable_for:
        errors.append(
            f"{sample_id}: mask not_suitable_for must include: "
            f"{sorted(forbidden - not_suitable_for)}"
        )


def validate_case_assets(
    *,
    dataset_root: Path,
    case_path: Path,
    case: Case,
    manifest: DatasetManifest,
    errors: list[str],
    warnings: list[str],
) -> tuple[int, int]:
    image_hashes: set[str] = set()
    image_sizes_by_role: dict[str, tuple[int, int]] = {}
    valid_image_count = 0
    for image in case.post.images:
        image_path = validate_referenced_file(
            case_path.parent,
            image.path,
            manifest.sample_id,
            f"CaseImage[{image.image_id}]",
            errors,
        )
        if image_path is None:
            continue
        actual_hash = sha256_file(image_path)
        if actual_hash != image.sha256:
            errors.append(
                f"INPUT_HASH_MISMATCH: {manifest.sample_id} image {image.image_id} "
                f"expected {image.sha256}, got {actual_hash}"
            )
            continue
        try:
            with Image.open(image_path) as decoded:
                decoded.load()
                image_sizes_by_role[image.role.casefold()] = decoded.size
        except (OSError, UnidentifiedImageError) as exc:
            errors.append(
                f"{manifest.sample_id}: image {image.image_id} cannot be decoded: {exc}"
            )
            continue
        image_hashes.add(actual_hash)
        valid_image_count += 1

    undeclared_hashes = image_hashes - set(manifest.original_asset_sha256)
    if undeclared_hashes:
        errors.append(
            f"{manifest.sample_id}: CaseImage hashes missing from original_asset_sha256"
        )

    for text_span in manifest.text_spans:
        if text_span.end > len(case.post.content):
            errors.append(
                f"{manifest.sample_id}: text span {text_span.start}:{text_span.end} "
                "exceeds post.content"
            )

    known_comment_ids = {comment.comment_id for comment in case.comments}
    unknown_comment_ids = set(manifest.comment_cluster_labels) - known_comment_ids
    if unknown_comment_ids:
        errors.append(
            f"{manifest.sample_id}: comment_cluster_labels references missing comment "
            f"{min(unknown_comment_ids)}"
        )

    expected_mask_size = image_sizes_by_role.get("after")
    valid_mask_count = 0
    for mask_value in manifest.image_mask_paths:
        mask_path = validate_referenced_file(
            dataset_root,
            mask_value,
            manifest.sample_id,
            "image_mask_paths",
            errors,
        )
        if mask_path is None:
            continue
        try:
            with Image.open(mask_path) as mask:
                mask.load()
                mask_size = mask.size
                mask_mode = mask.mode
                extrema = mask.convert("L").getextrema()
        except (OSError, UnidentifiedImageError) as exc:
            errors.append(f"{manifest.sample_id}: mask cannot be decoded: {exc}")
            continue
        if mask_mode not in {"1", "L"}:
            errors.append(
                f"{manifest.sample_id}: mask must use mode 1 or L, got {mask_mode}"
            )
        if expected_mask_size is None:
            warnings.append(
                f"{manifest.sample_id}: no after image role; mask size was not compared"
            )
        elif mask_size != expected_mask_size:
            errors.append(
                f"{manifest.sample_id}: mask size {mask_size} does not match "
                f"after image size {expected_mask_size}"
            )
        if extrema is None or extrema[1] == 0:
            errors.append(f"{manifest.sample_id}: mask contains no labeled pixels")
        validate_annotation_metadata(
            case_path=case_path,
            case=case,
            manifest=manifest,
            mask_path=mask_path,
            mask_size=mask_size,
            mask_extrema=extrema,
            errors=errors,
        )
        valid_mask_count += 1
    return valid_image_count, valid_mask_count


def validate_complete_cases(
    dataset_root: Path, records: list[dict[str, Any]]
) -> tuple[list[str], list[str], dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []
    seen_ids: set[str] = set()
    group_splits: dict[str, set[str]] = defaultdict(set)
    valid_case_count = 0
    valid_image_count = 0
    valid_mask_count = 0

    for record in records:
        line_number = record["__line_number"]
        record_id = str(record.get("sample_id", f"line {line_number}"))
        schema_input = {
            key: value for key, value in record.items() if key != "__line_number"
        }
        try:
            manifest = DatasetManifest.model_validate(schema_input)
        except ValidationError as exc:
            errors.extend(format_schema_errors(record_id, exc))
            continue
        if record_id in seen_ids:
            errors.append(f"{record_id}: duplicate sample_id")
        seen_ids.add(record_id)

        split = manifest.split.value
        group_splits[manifest.group_id].add(split)

        case_path = validate_referenced_file(
            dataset_root,
            manifest.case_path,
            record_id,
            "case_path",
            errors,
        )
        if case_path is not None:
            case = load_complete_case(case_path, manifest, errors)
            if case is not None:
                valid_case_count += 1
                images, masks = validate_case_assets(
                    dataset_root=dataset_root,
                    case_path=case_path,
                    case=case,
                    manifest=manifest,
                    errors=errors,
                    warnings=warnings,
                )
                valid_image_count += images
                valid_mask_count += masks

    for group_id, splits in group_splits.items():
        if len(splits) > 1:
            errors.append(f"group_id {group_id} leaks across splits: {sorted(splits)}")

    stats = {
        "record_count": len(records),
        "unique_sample_count": len(seen_ids),
        "group_count": len(group_splits),
        "schema_valid_case_count": valid_case_count,
        "hash_and_decode_valid_image_count": valid_image_count,
        "decode_valid_mask_count": valid_mask_count,
        "profile": "complete_cases",
    }
    return errors, warnings, stats


def find_manifest(dataset_root: Path, requested: Path | None) -> Path:
    if requested is not None:
        return requested
    candidates = [
        dataset_root / "dataset_manifest.jsonl",
        dataset_root / "manifest.jsonl",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("dataset_manifest.jsonl or manifest.jsonl not found")


def validate(dataset_root: Path, manifest_path: Path) -> dict[str, Any]:
    records, parse_errors = load_jsonl(manifest_path)
    if not records:
        return {
            "status": "failed",
            "profile": "unknown",
            "errors": parse_errors or ["manifest contains no records"],
            "warnings": [],
            "stats": {"record_count": 0},
        }

    if "sample_id" in records[0]:
        errors, warnings, stats = validate_complete_cases(dataset_root, records)
    elif "pair_id" in records[0]:
        errors, warnings, stats = validate_source_pairs(dataset_root, records)
    else:
        errors = ["cannot infer manifest profile from first record"]
        warnings = []
        stats = {"record_count": len(records), "profile": "unknown"}

    errors = parse_errors + errors
    return {
        "status": "passed_with_warnings"
        if warnings and not errors
        else ("passed" if not errors else "failed"),
        "manifest": str(manifest_path),
        "errors": errors,
        "warnings": warnings,
        "stats": stats,
    }


def main() -> int:
    args = parse_args()
    dataset_root = args.dataset_root.resolve()
    if not dataset_root.is_dir():
        print(
            json.dumps(
                {"status": "failed", "errors": ["dataset root not found"]},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 2

    try:
        manifest_path = find_manifest(dataset_root, args.manifest)
        report = validate(dataset_root, manifest_path)
    except (OSError, ValueError) as exc:
        report = {"status": "failed", "errors": [str(exc)], "warnings": [], "stats": {}}

    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    print(rendered)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0 if report["status"] != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
