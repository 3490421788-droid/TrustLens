import hashlib
import json
from pathlib import Path

import pytest

from scripts.validate_claim_training_model_snapshot import (
    EXPECTED_METADATA,
    FROZEN_LOCK_SHA256,
    SnapshotError,
    load_lock,
    validate,
)


def fixture(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "model"
    root.mkdir(parents=True)
    payload = b"model-fixture\n"
    (root / "asset.bin").write_bytes(payload)
    lock = {
        **EXPECTED_METADATA,
        "files": [
            {
                "path": "asset.bin",
                "bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        ],
        "source_evidence": [],
    }
    lock_path = tmp_path / "lock.json"
    lock_path.write_bytes((json.dumps(lock, indent=2) + "\n").encode())
    return lock_path, root


def validate_fixture(lock: Path, root: Path) -> dict[str, object]:
    digest = hashlib.sha256(lock.read_bytes()).hexdigest()
    return validate(lock, root, expected_lock_sha256=digest)


def test_exact_snapshot_passes_without_training_authority(tmp_path: Path) -> None:
    lock, root = fixture(tmp_path)
    result = validate_fixture(lock, root)
    assert result["status"] == "verified_candidate_assets_only"
    assert result["training_authorized"] is False


@pytest.mark.parametrize("change", ["extra", "missing", "content"])
def test_member_and_hash_drift_fail_closed(tmp_path: Path, change: str) -> None:
    lock, root = fixture(tmp_path)
    if change == "extra":
        (root / "extra.bin").write_bytes(b"x")
        message = "MEMBER_SET_MISMATCH"
    elif change == "missing":
        (root / "asset.bin").unlink()
        message = "MEMBER_SET_MISMATCH"
    else:
        (root / "asset.bin").write_bytes(b"other-fixture\n")
        message = "SHA256_MISMATCH"
    with pytest.raises(SnapshotError, match=message):
        validate_fixture(lock, root)


def test_permission_or_redistribution_expansion_is_rejected(tmp_path: Path) -> None:
    lock, root = fixture(tmp_path)
    value = json.loads(lock.read_text("utf-8"))
    value["competition_use_status"] = "APPROVED"
    lock.write_bytes((json.dumps(value, indent=2) + "\n").encode())
    with pytest.raises(SnapshotError, match="LOCK_METADATA_MISMATCH:competition"):
        validate_fixture(lock, root)

    lock, root = fixture(tmp_path / "second")
    value = json.loads(lock.read_text("utf-8"))
    value["redistribution_status"] = "PUBLIC"
    lock.write_bytes((json.dumps(value, indent=2) + "\n").encode())
    with pytest.raises(SnapshotError, match="LOCK_METADATA_MISMATCH:redistribution"):
        validate_fixture(lock, root)


def test_unknown_authority_field_is_rejected(tmp_path: Path) -> None:
    lock, root = fixture(tmp_path)
    value = json.loads(lock.read_text("utf-8"))
    value["training_authorized"] = True
    lock.write_bytes((json.dumps(value, indent=2) + "\n").encode())
    with pytest.raises(SnapshotError, match="LOCK_FIELDS_MISMATCH"):
        validate_fixture(lock, root)


@pytest.mark.parametrize(
    "field",
    [
        "model_revision",
        "code_commit",
        "code_license",
        "model_card_license_declaration",
        "training_data_notice",
        "name",
    ],
)
def test_critical_metadata_drift_is_rejected(tmp_path: Path, field: str) -> None:
    lock, root = fixture(tmp_path)
    value = json.loads(lock.read_text("utf-8"))
    value[field] = "untrusted"
    lock.write_bytes((json.dumps(value, indent=2) + "\n").encode())
    with pytest.raises(SnapshotError, match=f"LOCK_METADATA_MISMATCH:{field}"):
        validate_fixture(lock, root)


def test_committed_lock_is_lf_and_bound_to_frozen_sha() -> None:
    lock_path = (
        Path(__file__).resolve().parents[1]
        / "models/member-b-claim-training-model.candidate.lock.json"
    )
    payload = lock_path.read_bytes()
    assert b"\r" not in payload
    assert payload.endswith(b"\n")
    assert hashlib.sha256(payload).hexdigest() == FROZEN_LOCK_SHA256
    lock, loaded = load_lock(lock_path)
    assert loaded == payload
    assert lock["license_review_sha"] == "f339bf4c1de931a64829eb8fd83bb4aeda652850"
