from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

import services.api.uploads as uploads_module
from services.api.uploads import CaseUploadTransaction
from src.schemas import Case


def _transaction(
    tmp_path: Path,
    valid_case: Case,
    *,
    token: str = "owned-token",
) -> CaseUploadTransaction:
    data_root = tmp_path / "cases"
    working_root = data_root / ".upload-working"
    payload_root = working_root / "payload"
    final_root = data_root / valid_case.case_id
    payload_root.mkdir(parents=True)
    claim_root = tmp_path / ".trustlens-upload-claims"
    claim_root.mkdir()
    return CaseUploadTransaction(
        case=valid_case,
        data_root=data_root,
        working_root=working_root,
        payload_root=payload_root,
        final_root=final_root,
        claim_path=claim_root / f"{valid_case.case_id}.claim",
        token=token,
        expected_hashes={},
        expected_directories=frozenset(),
    )


def test_publish_and_finalize_remove_only_internal_claim(
    tmp_path: Path,
    valid_case: Case,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    image = transaction.payload_root / "image.png"
    image.write_bytes(b"payload")
    transaction.expected_hashes = {"image.png": hashlib.sha256(b"payload").hexdigest()}
    uploads_module._create_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
    )

    transaction.publish()
    transaction.finalize()

    assert (transaction.final_root / "image.png").read_bytes() == b"payload"
    assert not transaction.claim_path.exists()
    assert not transaction.working_root.exists()


def test_rollback_does_not_delete_directory_after_claim_ownership_loss(
    tmp_path: Path,
    valid_case: Case,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    transaction.final_root.mkdir(parents=True)
    sentinel = transaction.final_root / "sentinel.bin"
    sentinel.write_bytes(b"new-owner")
    uploads_module._create_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
    )
    owned_marker = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        transaction.token,
    )
    owned_marker.unlink()
    different_token = "different-token"
    foreign_marker = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        different_token,
    )
    uploads_module._write_json(
        foreign_marker,
        uploads_module._claim_payload(valid_case.case_id, different_token),
    )
    transaction.published = True

    transaction.rollback()

    assert sentinel.read_bytes() == b"new-owner"
    assert transaction.final_root.exists()
    assert uploads_module._read_claim_state(
        transaction.claim_path,
        valid_case.case_id,
    ) == (
        uploads_module.CLAIM_STATUS_PUBLISHING,
        different_token,
    )


def test_publish_conflict_preserves_preexisting_directory(
    tmp_path: Path,
    valid_case: Case,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    transaction.final_root.mkdir(parents=True)
    sentinel = transaction.final_root / "sentinel.bin"
    sentinel.write_bytes(b"preserve")

    try:
        transaction.publish()
    except ValueError as error:
        assert getattr(error, "code", None) == "CASE_STORAGE_ALREADY_EXISTS"
    else:
        raise AssertionError("publication conflict was not rejected")

    assert sentinel.read_bytes() == b"preserve"


def test_claim_transition_preserves_owner_replaced_after_check(
    tmp_path: Path,
    valid_case: Case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    uploads_module._create_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
    )
    owned_marker = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        transaction.token,
    )
    foreign_token = "foreign-token"
    foreign_marker = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )
    original_rename = Path.rename
    original_unlink = Path.unlink

    def replace_owner_then_rename(path: Path, target: Path) -> Path:
        if path == owned_marker:
            original_unlink(path)
            uploads_module._write_json(
                foreign_marker,
                uploads_module._claim_payload(valid_case.case_id, foreign_token),
            )
        return original_rename(path, target)

    monkeypatch.setattr(Path, "rename", replace_owner_then_rename)

    changed = uploads_module._transition_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        uploads_module.CLAIM_STATUS_ROLLBACK_PENDING,
    )

    assert changed is False
    assert uploads_module._read_claim_state(
        transaction.claim_path,
        valid_case.case_id,
    ) == (uploads_module.CLAIM_STATUS_PUBLISHING, foreign_token)


def test_claim_removal_preserves_owner_replaced_after_check(
    tmp_path: Path,
    valid_case: Case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    uploads_module._create_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
    )
    owned_marker = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        transaction.token,
    )
    foreign_token = "foreign-token"
    foreign_marker = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )
    original_unlink = Path.unlink

    def replace_owner_then_unlink(path: Path, *args: object, **kwargs: object) -> None:
        if path == owned_marker:
            original_unlink(path, *args, **kwargs)
            uploads_module._write_json(
                foreign_marker,
                uploads_module._claim_payload(valid_case.case_id, foreign_token),
            )
            return
        original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", replace_owner_then_unlink)

    removed = uploads_module._remove_owned_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
        {uploads_module.CLAIM_STATUS_PUBLISHING},
    )

    assert removed is False
    assert uploads_module._read_claim_state(
        transaction.claim_path,
        valid_case.case_id,
    ) == (uploads_module.CLAIM_STATUS_PUBLISHING, foreign_token)


def test_rollback_recovery_preserves_target_when_owner_changes(
    tmp_path: Path,
    valid_case: Case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    transaction.final_root.mkdir()
    sentinel = transaction.final_root / "sentinel.bin"
    sentinel.write_bytes(b"preserve")
    uploads_module._create_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
    )
    assert uploads_module._transition_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        uploads_module.CLAIM_STATUS_ROLLBACK_PENDING,
    )
    rollback_marker = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_ROLLBACK_PENDING,
        transaction.token,
    )
    foreign_token = "foreign-token"
    foreign_marker = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )
    original_rename = Path.rename
    original_unlink = Path.unlink

    def replace_owner_then_rename(path: Path, target: Path) -> Path:
        if path == rollback_marker:
            original_unlink(path)
            uploads_module._write_json(
                foreign_marker,
                uploads_module._claim_payload(valid_case.case_id, foreign_token),
            )
        return original_rename(path, target)

    monkeypatch.setattr(Path, "rename", replace_owner_then_rename)

    with pytest.raises(uploads_module.UploadError) as error:
        uploads_module._recover_pending_storage(
            transaction.data_root,
            transaction.claim_path.parent,
            valid_case.case_id,
        )

    assert error.value.code == "UPLOAD_CLEANUP_PENDING"
    assert sentinel.read_bytes() == b"preserve"
    assert uploads_module._read_claim_state(
        transaction.claim_path,
        valid_case.case_id,
    ) == (uploads_module.CLAIM_STATUS_PUBLISHING, foreign_token)
