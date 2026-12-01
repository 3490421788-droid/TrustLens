"""Build a deterministic, evidence-only B-STRESS-01 review handoff."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any
from uuid import uuid4

FIXED_ZIP_TIMESTAMP = (2026, 1, 1, 0, 0, 0)
PROTECTED_SUFFIXES = {
    ".bin",
    ".ckpt",
    ".gguf",
    ".onnx",
    ".pb",
    ".pt",
    ".pth",
    ".safetensors",
}
SENSITIVE_PATTERNS = (
    re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(
        rb'"(?:api[_-]?key|access[_-]?token|password)"\s*:\s*"[^"\s]+"', re.IGNORECASE
    ),
    re.compile(rb"authorization\s*:\s*bearer\s+\S+", re.IGNORECASE),
)


def _expected_sources(project_root: Path) -> dict[str, Path]:
    http_root = project_root / "artifacts" / "http_stability_20_2026-09-11"
    sources = {
        "reports/int-m2-local-stress-summary-2026-09-11.md": (
            project_root
            / "docs"
            / "implementation_records"
            / "int-m2-local-stress-summary-2026-09-11.md"
        ),
        "reports/aide_before_stability_20_2026-09-11.json": (
            project_root / "artifacts" / "aide_before_stability_20_2026-09-11.json"
        ),
        "reports/aide_after_stability_20_2026-09-11.json": (
            project_root / "artifacts" / "aide_after_stability_20_2026-09-11.json"
        ),
        "reports/review_stability_1000x20_2026-09-11.json": (
            project_root / "artifacts" / "review_stability_1000x20_2026-09-11.json"
        ),
        "http_runs/summary_20.json": http_root / "summary_20.json",
        "http_runs/interim_summary.json": http_root / "interim_summary.json",
        "http_runs/evaluation_readiness_20.json": (
            http_root / "evaluation_readiness_20.json"
        ),
    }
    for index in range(1, 21):
        name = f"run_{index:02d}.json"
        sources[f"http_runs/{name}"] = http_root / name
    return sources


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _validate_payload(member: str, payload: bytes) -> None:
    suffix = Path(member).suffix.lower()
    if suffix in PROTECTED_SUFFIXES:
        raise ValueError(f"MODEL_WEIGHT_FORBIDDEN:{member}")
    if suffix == ".json":
        value = json.loads(payload.decode("utf-8-sig"))
        if not isinstance(value, dict):
            raise TypeError(f"JSON_OBJECT_REQUIRED:{member}")
    for pattern in SENSITIVE_PATTERNS:
        if pattern.search(payload):
            raise ValueError(f"SENSITIVE_VALUE_FORBIDDEN:{member}")


def _write_zip(source_root: Path, archive_path: Path) -> None:
    with zipfile.ZipFile(
        archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for source in sorted(path for path in source_root.rglob("*") if path.is_file()):
            member = source.relative_to(source_root).as_posix()
            info = zipfile.ZipInfo(member, FIXED_ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, source.read_bytes())


def _verify_zip(archive_path: Path, expected_payloads: dict[str, bytes]) -> None:
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected_payloads):
            raise ValueError("ZIP_MEMBER_SET_MISMATCH")
        if archive.testzip() is not None:
            raise ValueError("ZIP_CRC_MISMATCH")
        for member, expected in expected_payloads.items():
            if archive.read(member) != expected:
                raise ValueError(f"ZIP_PAYLOAD_MISMATCH:{member}")


def build_stress_handoff(project_root: Path, output_dir: Path) -> dict[str, Any]:
    """Freeze the exact allowlist, emit a manifest, and verify the final ZIP."""

    project_root = project_root.resolve()
    output_dir = output_dir.resolve()
    archive_path = output_dir.with_suffix(".zip")
    if output_dir.exists() or archive_path.exists():
        raise FileExistsError("HANDOFF_OUTPUT_EXISTS")

    temporary = output_dir.with_name(f".{output_dir.name}.{uuid4().hex}.tmp")
    temporary_archive = archive_path.with_name(
        f".{archive_path.name}.{uuid4().hex}.tmp"
    )
    expected_payloads: dict[str, bytes] = {}
    try:
        temporary.mkdir(parents=True)
        entries: list[dict[str, Any]] = []
        for member, source in _expected_sources(project_root).items():
            if not source.is_file():
                raise FileNotFoundError(f"HANDOFF_SOURCE_MISSING:{source}")
            payload = source.read_bytes()
            _validate_payload(member, payload)
            destination = temporary.joinpath(*member.split("/"))
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(payload)
            frozen = destination.read_bytes()
            if frozen != payload:
                raise ValueError(f"FROZEN_PAYLOAD_MISMATCH:{member}")
            expected_payloads[member] = frozen
            entries.append(
                {"path": member, "bytes": len(frozen), "sha256": _sha256(frozen)}
            )

        manifest = {
            "schema_version": "b_stress_private_review_handoff_1.0",
            "task_id": "B-STRESS-01",
            "file_count": len(entries),
            "files": entries,
            "contains_model_weights": False,
            "contains_raw_case_data": False,
            "git_distribution_allowed": False,
        }
        manifest_bytes = (
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode()
        readme_bytes = (
            b"Private B-STRESS-01 audit handoff. Verify manifest hashes before review.\n"
            b"Contains reports and validated Run snapshots only; no model weights or raw case data.\n"
            b"Do not commit this package to Git.\n"
        )
        (temporary / "manifest.json").write_bytes(manifest_bytes)
        (temporary / "README.txt").write_bytes(readme_bytes)
        expected_payloads["manifest.json"] = manifest_bytes
        expected_payloads["README.txt"] = readme_bytes

        _write_zip(temporary, temporary_archive)
        _verify_zip(temporary_archive, expected_payloads)
        temporary.replace(output_dir)
        temporary_archive.replace(archive_path)
        _verify_zip(archive_path, expected_payloads)
    except Exception:
        if temporary.exists():
            shutil.rmtree(temporary)
        temporary_archive.unlink(missing_ok=True)
        raise

    return {
        **manifest,
        "archive_sha256": _sha256(archive_path.read_bytes()),
        "archive_bytes": archive_path.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_root", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    try:
        result = build_stress_handoff(args.project_root, args.output_dir)
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}))
        return 1
    print(json.dumps({"status": "passed", **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
