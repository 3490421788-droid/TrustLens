"""Independently audit a prepared TrustLens test-dataset ZIP."""

from __future__ import annotations

import hashlib
import json
import re
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

from .image_release import ReleaseImageError, inspect_release_image

MANIFEST_NAME = "test_dataset/submission_manifest.jsonl"
ALLOWED_SAMPLE_FILE = re.compile(
    r"^test_dataset/[A-Za-z0-9][A-Za-z0-9_-]{0,63}/"
    r"(?:content\.txt|comments\.json|README\.txt|image_[1-9]\d*\.(?:jpg|jpeg|png|webp))$"
)
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
EMAIL_PATTERN = re.compile(r"(?i)(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CHINA_MOBILE_PATTERN = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
CHINA_ID_PATTERN = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
LOCAL_SOURCE_PATTERN = re.compile(r"(?i)(?:^|[\s\"'])(?:[A-Z]:[\\/]|file://)")
DEFAULT_APPROVED_LICENSES = {"team_authorized", "team_owned"}
README_REQUIRED_KEYS = {
    "comments_included",
    "data_version",
    "forgery_steps",
    "forgery_type",
    "ground_truth_label",
    "license_or_permission",
    "sample_id",
    "source_or_generation",
    "source_type",
}


def _check(name: str, is_passed: bool, detail: Any) -> dict[str, Any]:
    return {"name": name, "status": "passed" if is_passed else "failed", "detail": detail}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unsafe_archive_path(name: str) -> bool:
    path = PurePosixPath(name)
    return (
        not name
        or "\\" in name
        or ":" in name
        or path.is_absolute()
        or ".." in path.parts
        or any(part in {"", "."} for part in path.parts)
    )


def _load_manifest(payload: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    records: list[dict[str, Any]] = []
    try:
        lines = payload.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return [], ["manifest is not UTF-8"]
    for line_number, raw_line in enumerate(lines, start=1):
        if not raw_line.strip():
            continue
        try:
            record = json.loads(raw_line)
        except json.JSONDecodeError:
            errors.append(f"line {line_number}: invalid JSON")
            continue
        if not isinstance(record, dict):
            errors.append(f"line {line_number}: record must be an object")
            continue
        if set(record) != {"path", "size_bytes", "sha256"}:
            errors.append(f"line {line_number}: keys differ from the manifest contract")
            continue
        path = record["path"]
        size = record["size_bytes"]
        digest = record["sha256"]
        if not isinstance(path, str) or _unsafe_archive_path(path):
            errors.append(f"line {line_number}: unsafe path")
            continue
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            errors.append(f"line {line_number}: invalid size_bytes")
            continue
        if not isinstance(digest, str) or SHA256_PATTERN.fullmatch(digest) is None:
            errors.append(f"line {line_number}: invalid sha256")
            continue
        records.append(record)
    if not records and not errors:
        errors.append("manifest contains no records")
    return records, errors


def _privacy_findings(name: str, payload: bytes) -> list[dict[str, str]]:
    if not name.endswith((".txt", ".json")):
        return []
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        return [{"path": name, "reason": "text_not_utf8"}]
    reasons: list[str] = []
    if EMAIL_PATTERN.search(text):
        reasons.append("email_shaped_text")
    if CHINA_MOBILE_PATTERN.search(text):
        reasons.append("mobile_shaped_text")
    if CHINA_ID_PATTERN.search(text):
        reasons.append("national_id_shaped_text")
    normalized = text.replace("\\", "/").lower()
    if LOCAL_SOURCE_PATTERN.search(text) or "private_intake/" in normalized:
        reasons.append("local_or_private_source")
    return [{"path": name, "reason": reason} for reason in reasons]


def _image_findings(name: str, payload: bytes) -> list[dict[str, str]]:
    if PurePosixPath(name).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        return []
    try:
        inspect_release_image(payload, PurePosixPath(name).suffix)
    except ReleaseImageError as exc:
        return [{"path": name, "reason": exc.code}]
    return []


def _readme_findings(
    sample_id: str,
    payload: bytes,
    sample_file_names: set[str],
    approved_licenses: set[str],
) -> list[dict[str, str]]:
    path = f"test_dataset/{sample_id}/README.txt"
    try:
        lines = payload.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return [{"path": path, "reason": "readme_not_utf8"}]
    fields: dict[str, str] = {}
    mapping_names: set[str] = set()
    for line in lines:
        if line.startswith("- ") and " <- " in line:
            mapping_names.add(line[2:].split(" <- ", 1)[0])
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()

    findings: list[dict[str, str]] = []
    for key in sorted(README_REQUIRED_KEYS - set(fields)):
        findings.append({"path": path, "reason": f"missing_field_{key}"})
    if fields.get("sample_id") not in {None, sample_id}:
        findings.append({"path": path, "reason": "sample_id_mismatch"})
    permission = fields.get("license_or_permission")
    if permission is not None and permission not in approved_licenses:
        findings.append({"path": path, "reason": "permission_not_approved"})
    comments_included = fields.get("comments_included")
    if comments_included not in {None, "true", "false"}:
        findings.append({"path": path, "reason": "invalid_comments_included"})
    if comments_included == "true" and "comments.json" not in sample_file_names:
        findings.append({"path": path, "reason": "declared_comments_missing"})
    if comments_included == "false" and "comments.json" in sample_file_names:
        findings.append({"path": path, "reason": "undeclared_comments_present"})
    expected_images = {
        name for name in sample_file_names if name.startswith("image_")
    }
    if mapping_names != expected_images:
        findings.append({"path": path, "reason": "image_mapping_mismatch"})
    return findings


def build_submission_archive_audit(
    zip_path: Path,
    *,
    expected_sample_count: int | None = None,
    max_file_bytes: int = 20 * 1024 * 1024,
    max_total_bytes: int = 500 * 1024 * 1024,
    max_compression_ratio: float = 100.0,
    max_entries: int = 10_000,
    approved_licenses: set[str] | None = None,
) -> dict[str, Any]:
    """Validate one ZIP without extracting it or trusting its embedded manifest."""

    archive_path = zip_path.resolve()
    if not archive_path.is_file():
        raise ValueError(f"ZIP does not exist: {archive_path}")
    if (
        min(max_file_bytes, max_total_bytes, max_entries) <= 0
        or max_compression_ratio <= 0
    ):
        raise ValueError("archive limits must be positive")

    checks: list[dict[str, Any]] = []
    release_licenses = DEFAULT_APPROVED_LICENSES | set(approved_licenses or ())
    sample_files: dict[str, set[str]] = {}
    sample_readmes: dict[str, bytes] = {}
    names: list[str] = []
    with zipfile.ZipFile(archive_path, "r") as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos if not info.is_dir()]
        duplicate_names = sorted(
            name for name, count in Counter(names).items() if count > 1
        )
        unsafe_names = sorted(name for name in names if _unsafe_archive_path(name))
        unexpected_names = sorted(
            name
            for name in names
            if name != MANIFEST_NAME and ALLOWED_SAMPLE_FILE.fullmatch(name) is None
        )
        encrypted_names = sorted(info.filename for info in infos if info.flag_bits & 0x1)
        oversized_names = sorted(
            info.filename for info in infos if info.file_size > max_file_bytes
        )
        total_bytes = sum(info.file_size for info in infos)
        archive_file_bytes = archive_path.stat().st_size
        high_ratio_names = sorted(
            info.filename
            for info in infos
            if info.file_size / max(info.compress_size, 1) > max_compression_ratio
        )
        can_read_payloads = not (
            duplicate_names
            or unsafe_names
            or encrypted_names
            or oversized_names
            or total_bytes > max_total_bytes
            or archive_file_bytes > max_total_bytes
            or high_ratio_names
            or len(infos) > max_entries
        )
        corrupt_entry = archive.testzip() if can_read_payloads else "not_checked"
        checks.extend(
            [
                _check("archive_not_corrupt", corrupt_entry is None, corrupt_entry),
                _check("no_duplicate_entries", not duplicate_names, duplicate_names),
                _check("safe_paths", not unsafe_names, unsafe_names),
                _check("allowed_topology", not unexpected_names, unexpected_names),
                _check("no_encrypted_entries", not encrypted_names, encrypted_names),
                _check(
                    "archive_size_limits",
                    not oversized_names
                    and total_bytes <= max_total_bytes
                    and archive_file_bytes <= max_total_bytes
                    and len(infos) <= max_entries,
                    {
                        "archive_file_bytes": archive_file_bytes,
                        "entry_count": len(infos),
                        "max_file_bytes": max_file_bytes,
                        "max_entries": max_entries,
                        "max_total_bytes": max_total_bytes,
                        "total_bytes": total_bytes,
                        "oversized_files": oversized_names,
                    },
                ),
                _check(
                    "compression_ratio_limit",
                    not high_ratio_names,
                    {"maximum": max_compression_ratio, "files": high_ratio_names},
                ),
            ]
        )

        manifest_records: list[dict[str, Any]] = []
        manifest_errors: list[str] = []
        if MANIFEST_NAME not in names:
            manifest_errors.append("submission manifest is missing")
        elif can_read_payloads:
            manifest_records, manifest_errors = _load_manifest(archive.read(MANIFEST_NAME))
        checks.append(_check("manifest_contract", not manifest_errors, manifest_errors))

        integrity_findings: list[dict[str, Any]] = []
        privacy_findings: list[dict[str, str]] = []
        image_findings: list[dict[str, str]] = []
        if can_read_payloads and not manifest_errors:
            declared_paths = [str(record["path"]) for record in manifest_records]
            if len(declared_paths) != len(set(declared_paths)):
                integrity_findings.append({"reason": "duplicate_manifest_path"})
            declared_names = {f"test_dataset/{path}" for path in declared_paths}
            actual_payload_names = set(names) - {MANIFEST_NAME}
            if declared_names != actual_payload_names:
                integrity_findings.append({"reason": "manifest_entry_set_mismatch"})
            for record in manifest_records:
                name = f"test_dataset/{record['path']}"
                if name not in actual_payload_names:
                    continue
                payload = archive.read(name)
                if len(payload) != record["size_bytes"]:
                    integrity_findings.append({"path": name, "reason": "size_mismatch"})
                if hashlib.sha256(payload).hexdigest() != record["sha256"]:
                    integrity_findings.append({"path": name, "reason": "sha256_mismatch"})
                privacy_findings.extend(_privacy_findings(name, payload))
                image_findings.extend(_image_findings(name, payload))
                parts = PurePosixPath(name).parts
                if len(parts) == 3:
                    sample_files.setdefault(parts[1], set()).add(parts[2])
                    if parts[2] == "README.txt":
                        sample_readmes[parts[1]] = payload
        checks.append(
            _check("manifest_payload_integrity", not integrity_findings, integrity_findings)
        )

        topology_findings: list[dict[str, str]] = []
        for sample_id, files in sorted(sample_files.items()):
            for required_name in ("content.txt", "README.txt"):
                if required_name not in files:
                    topology_findings.append(
                        {"sample_id": sample_id, "reason": f"missing_{required_name}"}
                    )
            if not any(name.startswith("image_") for name in files):
                topology_findings.append({"sample_id": sample_id, "reason": "missing_image"})
        if expected_sample_count is not None and len(sample_files) != expected_sample_count:
            topology_findings.append(
                {
                    "sample_id": "*",
                    "reason": f"sample_count_{len(sample_files)}_expected_{expected_sample_count}",
                }
            )
        checks.append(_check("sample_topology", not topology_findings, topology_findings))
        readme_findings: list[dict[str, str]] = []
        for sample_id, payload in sorted(sample_readmes.items()):
            readme_findings.extend(
                _readme_findings(
                    sample_id,
                    payload,
                    sample_files[sample_id],
                    release_licenses,
                )
            )
        checks.append(_check("sample_release_metadata", not readme_findings, readme_findings))
        checks.append(_check("image_decode_and_pixels", not image_findings, image_findings))
        checks.append(_check("presentation_privacy", not privacy_findings, privacy_findings))

    failed_checks = [item["name"] for item in checks if item["status"] == "failed"]
    return {
        "schema_version": "submission_archive_audit_1.0",
        "status": "passed" if not failed_checks else "failed",
        "zip_path": str(archive_path),
        "zip_sha256": _sha256_file(archive_path),
        "sample_count": len(sample_files),
        "file_count": len(names),
        "checks": checks,
        "failed_checks": failed_checks,
    }
