"""Audit a B-STRESS-01 review ZIP without extracting it to disk."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.build_stress_review_handoff import (
    PROTECTED_SUFFIXES,
    _expected_sources,
    _sha256,
    _validate_payload,
)


def _safe_member(name: str) -> PurePosixPath:
    if not name or "\\" in name or ":" in name:
        raise ValueError(f"ZIP_MEMBER_PATH_UNSAFE:{name}")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError(f"ZIP_MEMBER_PATH_UNSAFE:{name}")
    if path.suffix.lower() in PROTECTED_SUFFIXES:
        raise ValueError(f"MODEL_WEIGHT_FORBIDDEN:{name}")
    return path


def audit_stress_handoff(archive_path: Path) -> dict[str, Any]:
    """Validate the exact member set and every manifest-declared payload hash."""

    expected_evidence = set(_expected_sources(PROJECT_ROOT))
    expected_members = expected_evidence | {"manifest.json", "README.txt"}
    with zipfile.ZipFile(archive_path) as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        for info in infos:
            _safe_member(info.filename)
            if info.flag_bits & 0x1:
                raise ValueError(f"ZIP_ENCRYPTED_MEMBER_FORBIDDEN:{info.filename}")
        if len(names) != len(set(names)):
            raise ValueError("ZIP_DUPLICATE_MEMBER")
        if set(names) != expected_members:
            raise ValueError("ZIP_MEMBER_SET_MISMATCH")
        if archive.testzip() is not None:
            raise ValueError("ZIP_CRC_MISMATCH")

        manifest_payload = archive.read("manifest.json")
        _validate_payload("manifest.json", manifest_payload)
        manifest = json.loads(manifest_payload.decode("utf-8-sig"))
        if manifest.get("schema_version") != "b_stress_private_review_handoff_1.0":
            raise ValueError("MANIFEST_SCHEMA_INVALID")
        if manifest.get("task_id") != "B-STRESS-01":
            raise ValueError("MANIFEST_TASK_INVALID")
        if manifest.get("contains_model_weights") is not False:
            raise ValueError("MANIFEST_MODEL_WEIGHT_BOUNDARY_INVALID")
        if manifest.get("contains_raw_case_data") is not False:
            raise ValueError("MANIFEST_RAW_CASE_BOUNDARY_INVALID")
        if manifest.get("git_distribution_allowed") is not False:
            raise ValueError("MANIFEST_GIT_BOUNDARY_INVALID")

        entries = manifest.get("files")
        if not isinstance(entries, list) or manifest.get("file_count") != len(entries):
            raise ValueError("MANIFEST_FILE_COUNT_INVALID")
        registry: dict[str, dict[str, Any]] = {}
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                raise TypeError("MANIFEST_FILE_ENTRY_INVALID")
            member = entry["path"]
            _safe_member(member)
            if member in registry:
                raise ValueError("MANIFEST_DUPLICATE_FILE")
            registry[member] = entry
        if set(registry) != expected_evidence:
            raise ValueError("MANIFEST_FILE_SET_MISMATCH")

        for member, entry in registry.items():
            payload = archive.read(member)
            _validate_payload(member, payload)
            if entry.get("bytes") != len(payload) or entry.get("sha256") != _sha256(
                payload
            ):
                raise ValueError(f"MANIFEST_PAYLOAD_MISMATCH:{member}")

        readme = archive.read("README.txt")
        _validate_payload("README.txt", readme)
        if b"no model weights or raw case data" not in readme:
            raise ValueError("README_BOUNDARY_MISSING")

    return {
        "schema_version": "b_stress_private_review_audit_1.0",
        "status": "passed",
        "archive": str(archive_path.resolve()),
        "archive_sha256": _sha256(archive_path.read_bytes()),
        "evidence_file_count": len(registry),
        "zip_member_count": len(expected_members),
        "contains_model_weights": False,
        "contains_raw_case_data": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        result = audit_stress_handoff(args.archive)
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
