"""Build a private, hash-verified INT-M2 run handoff without model weights."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.demo.repository_audit import PROTECTED_SUFFIXES

FIXED_ZIP_TIMESTAMP = (2026, 1, 1, 0, 0, 0)
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
PROTECTED_MODEL_SUFFIXES = PROTECTED_SUFFIXES | {".gguf", ".pb"}
ALLOWED_ARTIFACT_MEDIA = {
    ".json": {"application/json"},
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".webp": {"image/webp"},
    ".svg": {"image/svg+xml"},
}
ALLOWED_ARTIFACT_KINDS = {"alignment", "mask", "raw_output", "visualization"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_object_bytes(payload: bytes) -> dict[str, Any]:
    value = json.loads(payload.decode("utf-8-sig"))
    if not isinstance(value, dict):
        raise TypeError("SNAPSHOT_OBJECT_REQUIRED")
    return value


def _safe_artifact_path(value: object) -> PurePosixPath:
    if not isinstance(value, str) or "\\" in value or ":" in value:
        raise ValueError("ARTIFACT_PATH_UNSAFE")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError("ARTIFACT_PATH_UNSAFE")
    if path.parts[0] != "artifacts":
        raise ValueError("ARTIFACT_PATH_OUTSIDE_RUNTIME_ROOT")
    return path


def _artifact_registry(snapshot: dict[str, Any]) -> dict[PurePosixPath, dict[str, str]]:
    evidence = snapshot.get("evidence")
    if not isinstance(evidence, list):
        raise TypeError("SNAPSHOT_EVIDENCE_LIST_REQUIRED")
    registry: dict[PurePosixPath, dict[str, str]] = {}
    for item in evidence:
        if not isinstance(item, dict):
            raise TypeError("EVIDENCE_OBJECT_REQUIRED")
        provenance = item.get("provenance")
        artifacts = (
            provenance.get("artifacts") if isinstance(provenance, dict) else None
        )
        if not isinstance(artifacts, list):
            raise TypeError("EVIDENCE_ARTIFACT_LIST_REQUIRED")
        for artifact in artifacts:
            if not isinstance(artifact, dict):
                raise TypeError("ARTIFACT_OBJECT_REQUIRED")
            path = _safe_artifact_path(artifact.get("path"))
            expected_sha256 = artifact.get("sha256")
            if (
                not isinstance(expected_sha256, str)
                or HEX_SHA256.fullmatch(expected_sha256) is None
            ):
                raise ValueError("ARTIFACT_SHA256_INVALID")
            kind = artifact.get("kind")
            media_type = artifact.get("media_type")
            if path.suffix.lower() in PROTECTED_MODEL_SUFFIXES:
                raise ValueError(f"MODEL_WEIGHT_FORBIDDEN:{path.as_posix()}")
            if (
                not isinstance(kind, str)
                or kind not in ALLOWED_ARTIFACT_KINDS
                or not isinstance(media_type, str)
                or media_type
                not in ALLOWED_ARTIFACT_MEDIA.get(path.suffix.lower(), set())
            ):
                raise ValueError(f"ARTIFACT_TYPE_FORBIDDEN:{path.as_posix()}")
            specification = {
                "sha256": expected_sha256,
                "kind": kind,
                "media_type": media_type,
            }
            if path in registry and registry[path] != specification:
                raise ValueError("ARTIFACT_PATH_HASH_CONFLICT")
            registry[path] = specification
    return registry


def _copy_artifact_to_frozen(
    source: Path, destination: Path, relative_path: PurePosixPath, expected_sha256: str
) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with (
        source.open("rb") as source_stream,
        destination.open("xb") as destination_stream,
    ):
        shutil.copyfileobj(source_stream, destination_stream, length=1024 * 1024)
    actual_sha256 = _sha256(destination)
    if actual_sha256 != expected_sha256:
        raise ValueError(f"FROZEN_ARTIFACT_SHA256_MISMATCH:{relative_path.as_posix()}")
    return {
        "path": relative_path.as_posix(),
        "bytes": destination.stat().st_size,
        "sha256": actual_sha256,
    }


def _verify_frozen_payload(
    root: Path,
    snapshot_sha256: str,
    artifacts: list[dict[str, Any]],
) -> None:
    if _sha256(root / "snapshot.json") != snapshot_sha256:
        raise ValueError("FROZEN_SNAPSHOT_SHA256_MISMATCH")
    for artifact in artifacts:
        relative_path = PurePosixPath(str(artifact["path"]))
        path = root / "runtime" / Path(*relative_path.parts)
        if (
            not path.is_file()
            or path.stat().st_size != artifact["bytes"]
            or _sha256(path) != artifact["sha256"]
        ):
            raise ValueError(
                f"FROZEN_ARTIFACT_SHA256_MISMATCH:{relative_path.as_posix()}"
            )


def _write_archive(source_root: Path, archive_path: Path) -> None:
    with zipfile.ZipFile(
        archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for source in sorted(path for path in source_root.rglob("*") if path.is_file()):
            relative = source.relative_to(source_root).as_posix()
            info = zipfile.ZipInfo(relative, FIXED_ZIP_TIMESTAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, source.read_bytes())


def _verify_archive(
    archive_path: Path,
    snapshot_sha256: str,
    artifacts: list[dict[str, Any]],
    manifest_bytes: bytes,
    readme_bytes: bytes,
) -> None:
    expected_members = {
        "manifest.json",
        "README.txt",
        "snapshot.json",
        *(f"runtime/{artifact['path']}" for artifact in artifacts),
    }
    try:
        with zipfile.ZipFile(archive_path) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or set(names) != expected_members:
                raise ValueError("ZIP_MEMBER_SET_MISMATCH")
            if archive.testzip() is not None:
                raise ValueError("ZIP_CRC_MISMATCH")
            if archive.read("manifest.json") != manifest_bytes:
                raise ValueError("ZIP_MANIFEST_MISMATCH")
            if archive.read("README.txt") != readme_bytes:
                raise ValueError("ZIP_README_MISMATCH")
            if (
                hashlib.sha256(archive.read("snapshot.json")).hexdigest()
                != snapshot_sha256
            ):
                raise ValueError("ZIP_SNAPSHOT_SHA256_MISMATCH")
            for artifact in artifacts:
                member = f"runtime/{artifact['path']}"
                payload = archive.read(member)
                if (
                    len(payload) != artifact["bytes"]
                    or hashlib.sha256(payload).hexdigest() != artifact["sha256"]
                ):
                    raise ValueError(f"ZIP_ARTIFACT_SHA256_MISMATCH:{artifact['path']}")
    except (KeyError, zipfile.BadZipFile) as exc:
        raise ValueError("ZIP_STRUCTURE_INVALID") from exc


def build_handoff(
    snapshot_path: Path,
    runtime_root: Path,
    output_dir: Path,
    *,
    expected_artifact_count: int = 14,
) -> dict[str, Any]:
    """Create a private directory and deterministic ZIP after verifying all hashes."""

    snapshot_path = snapshot_path.resolve()
    runtime_root = runtime_root.resolve()
    output_dir = output_dir.resolve()
    archive_path = output_dir.with_suffix(".zip")
    if output_dir.exists() or archive_path.exists():
        raise FileExistsError("HANDOFF_OUTPUT_EXISTS")
    owner = uuid4().hex
    temporary = output_dir.with_name(f".{output_dir.name}.{owner}.tmp")
    temporary_archive = archive_path.with_name(f".{archive_path.name}.{owner}.tmp")
    try:
        temporary.mkdir(parents=True)
        snapshot_bytes = snapshot_path.read_bytes()
        snapshot_sha256 = hashlib.sha256(snapshot_bytes).hexdigest()
        frozen_snapshot = temporary / "snapshot.json"
        frozen_snapshot.write_bytes(snapshot_bytes)
        snapshot = _load_object_bytes(frozen_snapshot.read_bytes())
        registry = _artifact_registry(snapshot)
        if len(registry) != expected_artifact_count:
            raise ValueError(
                f"ARTIFACT_COUNT_MISMATCH:{len(registry)}:{expected_artifact_count}"
            )
        contains_model_weights = any(
            path.suffix.lower() in PROTECTED_MODEL_SUFFIXES for path in registry
        )
        if contains_model_weights:
            raise ValueError("MODEL_WEIGHT_FORBIDDEN")

        verified: list[dict[str, Any]] = []
        for relative_path, specification in sorted(
            registry.items(), key=lambda item: item[0].as_posix()
        ):
            source = runtime_root.joinpath(*relative_path.parts).resolve()
            try:
                source.relative_to(runtime_root)
            except ValueError as exc:
                raise ValueError("ARTIFACT_PATH_OUTSIDE_RUNTIME_ROOT") from exc
            destination = temporary / "runtime" / Path(*relative_path.parts)
            if not source.is_file():
                raise FileNotFoundError(f"ARTIFACT_MISSING:{relative_path.as_posix()}")
            verified.append(
                _copy_artifact_to_frozen(
                    source,
                    destination,
                    relative_path,
                    specification["sha256"],
                )
            )
        _verify_frozen_payload(temporary, snapshot_sha256, verified)
        run = snapshot.get("run")
        run_id = run.get("run_id") if isinstance(run, dict) else None
        manifest = {
            "schema_version": "int_m2_private_run_handoff_1.0",
            "run_id": run_id,
            "case_id": snapshot.get("case_id"),
            "snapshot_sha256": snapshot_sha256,
            "artifact_count": len(verified),
            "artifacts": verified,
            "contains_model_weights": contains_model_weights,
            "git_distribution_allowed": False,
        }
        manifest_bytes = (
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode()
        (temporary / "manifest.json").write_bytes(manifest_bytes)
        readme_bytes = (
            b"Private INT-M2 audit handoff. Verify manifest hashes before replay.\n"
            b"This package contains one real run snapshot and referenced artifacts only.\n"
            b"It contains no model weights and must not be committed to Git.\n"
        )
        (temporary / "README.txt").write_bytes(readme_bytes)
        _verify_frozen_payload(temporary, snapshot_sha256, verified)
        _write_archive(temporary, temporary_archive)
        _verify_archive(
            temporary_archive,
            snapshot_sha256,
            verified,
            manifest_bytes,
            readme_bytes,
        )
        temporary.replace(output_dir)
        temporary_archive.replace(archive_path)
        _verify_archive(
            archive_path,
            snapshot_sha256,
            verified,
            manifest_bytes,
            readme_bytes,
        )
    except Exception:
        if temporary.exists():
            shutil.rmtree(temporary)
        if output_dir.exists():
            shutil.rmtree(output_dir)
        archive_path.unlink(missing_ok=True)
        temporary_archive.unlink(missing_ok=True)
        raise

    return {
        **manifest,
        "archive_sha256": _sha256(archive_path),
        "archive_bytes": archive_path.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("runtime_root", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--expected-artifact-count", type=int, default=14)
    args = parser.parse_args()
    try:
        result = build_handoff(
            args.snapshot,
            args.runtime_root,
            args.output_dir,
            expected_artifact_count=args.expected_artifact_count,
        )
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}))
        return 1
    print(json.dumps({"status": "passed", **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
