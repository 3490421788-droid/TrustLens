"""Validate the exact local MacBERT candidate snapshot without loading it."""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
from pathlib import Path


class SnapshotError(RuntimeError):
    """The candidate model snapshot is incomplete or has drifted."""


LOCK_FIELDS = {
    "schema_version",
    "status",
    "checked_at",
    "model_root",
    "name",
    "role",
    "model_repository",
    "model_revision",
    "model_card_license_declaration",
    "code_repository",
    "code_commit",
    "code_license",
    "training_data_notice",
    "competition_use_status",
    "license_review_sha",
    "redistribution_status",
    "required_loader",
    "excluded_assets",
    "source_evidence",
    "files",
}

FROZEN_LOCK_SHA256 = "22054c7b26b51cf5132243dfbcee162b77c165c7504aa223bc80239b103d8c9c"
EXPECTED_METADATA = {
    "schema_version": "claim_training_model_candidate_lock_v1",
    "status": "CANDIDATE_ASSETS_VERIFIED_LICENSE_APPROVED_RESTRICTED",
    "checked_at": "2026-09-15",
    "model_root": "$TRUSTLENS_MODEL_ROOT/macbert-base-a986e004",
    "name": "hfl/chinese-macbert-base",
    "role": "claim_type_multi_label_training_smoke",
    "model_repository": "https://huggingface.co/hfl/chinese-macbert-base",
    "model_revision": "a986e004d2a7f2a1c2f5a3edef4e20604a974ed1",
    "model_card_license_declaration": "apache-2.0",
    "code_repository": "https://github.com/ymcui/MacBERT",
    "code_commit": "9a72882bf097fb2edd2ea5adeb4e0330b374ac2c",
    "code_license": "Apache-2.0",
    "training_data_notice": "Upstream states that it cannot release the pretraining corpus because it lacks redistribution rights. No upstream corpus is included; provenance and terms of that corpus are not independently verifiable from the repository.",
    "competition_use_status": "APPROVED_RESTRICTED_SUPERVISED_CLAIM_TYPE_TRAINING_SMOKE",
    "license_review_sha": "f339bf4c1de931a64829eb8fd83bb4aeda652850",
    "redistribution_status": "DO_NOT_REDISTRIBUTE_PENDING_FINAL_PACKAGE_REVIEW",
    "required_loader": "BertTokenizer/BertModel compatible loader; downstream multi-label head is project code",
    "excluded_assets": ["flax_model.msgpack", "tf_model.h5"],
}


def _reparse(path: Path) -> bool:
    try:
        metadata = path.lstat()
    except OSError:
        return False
    return path.is_symlink() or bool(
        getattr(metadata, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_lock(
    lock_path: Path, *, expected_sha256: str = FROZEN_LOCK_SHA256
) -> tuple[dict[str, object], bytes]:
    if _reparse(lock_path) or not lock_path.is_file():
        raise SnapshotError("LOCK_NOT_REGULAR_FILE")
    lock_bytes = lock_path.read_bytes()
    if b"\r" in lock_bytes or not lock_bytes.endswith(b"\n"):
        raise SnapshotError("LOCK_NOT_UTF8_LF")
    try:
        lock = json.loads(lock_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SnapshotError("LOCK_INVALID") from exc
    if not isinstance(lock, dict) or set(lock) != LOCK_FIELDS:
        raise SnapshotError("LOCK_FIELDS_MISMATCH")
    actual_sha256 = hashlib.sha256(lock_bytes).hexdigest()
    if actual_sha256 != expected_sha256:
        raise SnapshotError("LOCK_SHA256_MISMATCH")
    for field, expected in EXPECTED_METADATA.items():
        if type(lock.get(field)) is not type(expected) or lock.get(field) != expected:
            raise SnapshotError(f"LOCK_METADATA_MISMATCH:{field}")
    return lock, lock_bytes


def validate(
    lock_path: Path,
    model_root: Path,
    *,
    expected_lock_sha256: str = FROZEN_LOCK_SHA256,
) -> dict[str, object]:
    lock, lock_bytes = load_lock(lock_path, expected_sha256=expected_lock_sha256)

    expected_rows = lock.get("files", []) + lock.get("source_evidence", [])
    if not isinstance(expected_rows, list) or not expected_rows:
        raise SnapshotError("LOCK_FILES_INVALID")
    expected: dict[str, tuple[int, str]] = {}
    for row in expected_rows:
        if not isinstance(row, dict) or set(row) not in (
            {"path", "bytes", "sha256"},
            {"path", "source_url", "bytes", "sha256"},
        ):
            raise SnapshotError("LOCK_FILE_FIELDS_INVALID")
        relative = row["path"]
        if (
            not isinstance(relative, str)
            or not relative
            or "\\" in relative
            or Path(relative).is_absolute()
            or ".." in Path(relative).parts
        ):
            raise SnapshotError("LOCK_FILE_PATH_INVALID")
        if relative in expected:
            raise SnapshotError("LOCK_FILE_DUPLICATE")
        if type(row["bytes"]) is not int or row["bytes"] < 1:
            raise SnapshotError("LOCK_FILE_SIZE_INVALID")
        if (
            not isinstance(row["sha256"], str)
            or len(row["sha256"]) != 64
            or any(char not in "0123456789abcdef" for char in row["sha256"])
        ):
            raise SnapshotError("LOCK_FILE_SHA256_INVALID")
        expected[relative] = (row["bytes"], row["sha256"])

    if _reparse(model_root) or not model_root.is_dir():
        raise SnapshotError("MODEL_ROOT_INVALID")
    actual: dict[str, Path] = {}
    for path in model_root.rglob("*"):
        if _reparse(path):
            raise SnapshotError("MODEL_SNAPSHOT_REPARSE_FORBIDDEN")
        if path.is_file():
            actual[path.relative_to(model_root).as_posix()] = path
    if set(actual) != set(expected):
        raise SnapshotError(
            f"MODEL_MEMBER_SET_MISMATCH missing={sorted(set(expected) - set(actual))} "
            f"unknown={sorted(set(actual) - set(expected))}"
        )
    for relative, path in actual.items():
        size, digest = expected[relative]
        if path.stat().st_size != size:
            raise SnapshotError(f"MODEL_FILE_SIZE_MISMATCH:{relative}")
        if _sha256(path) != digest:
            raise SnapshotError(f"MODEL_FILE_SHA256_MISMATCH:{relative}")
    return {
        "file_count": len(actual),
        "lock_sha256": hashlib.sha256(lock_bytes).hexdigest(),
        "license_review_sha": lock["license_review_sha"],
        "model_revision": lock["model_revision"],
        "status": "verified_candidate_assets_only",
        "training_authorized": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, required=True)
    parser.add_argument("--model-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = validate(args.lock, args.model_root)
    except SnapshotError as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
