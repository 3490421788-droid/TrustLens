from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

import services.api.uploads as uploads_module
from services.api.repositories import create_case
from services.api.uploads import CaseUploadTransaction
from src.schemas import Case


def _image_bytes() -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (16, 12), (31, 117, 191)).save(output, format="JPEG")
    return output.getvalue()


def _case_payload(case_id: str, image: bytes) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "case_id": case_id,
        "source_type": "user_upload",
        "post": {
            "content": "独立上传审查探针",
            "images": [
                {
                    "image_id": "img_01",
                    "path": "image.jpg",
                    "role": "target",
                    "sha256": hashlib.sha256(image).hexdigest(),
                }
            ],
        },
        "comments": [],
        "metadata": {
            "platform": "synthetic",
            "product_name": None,
            "ingested_at": "2026-08-11T16:00:00+08:00",
        },
    }


async def _upload(client: AsyncClient, payload: dict[str, object], image: bytes):
    return await client.post(
        "/api/cases/upload",
        data={"case_json": json.dumps(payload, ensure_ascii=False)},
        files={"files": ("image.jpg", image, "image/jpeg")},
    )


def _transaction(tmp_path: Path, case: Case) -> CaseUploadTransaction:
    data_root = tmp_path / "cases"
    data_root.mkdir()
    working_root = data_root / ".upload-test"
    payload_root = working_root / "payload"
    payload_root.mkdir(parents=True)
    claim_root = tmp_path / ".trustlens-upload-claims"
    claim_root.mkdir()
    return CaseUploadTransaction(
        case=case,
        data_root=data_root,
        working_root=working_root,
        payload_root=payload_root,
        final_root=data_root / case.case_id,
        claim_path=uploads_module._claim_directory(claim_root, case.case_id),
        token="owned-token",
        expected_hashes={},
        expected_directories=frozenset(),
    )


def test_retest_claim_transition_preserves_replaced_owner(
    tmp_path: Path,
    valid_case: Case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    uploads_module._create_claim(
        transaction.claim_path, valid_case.case_id, transaction.token
    )
    owned = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        transaction.token,
    )
    foreign_token = "foreign-token"
    foreign = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )
    original_rename, original_unlink = Path.rename, Path.unlink

    def replace_owner_then_rename(path: Path, target: Path) -> Path:
        if path == owned:
            original_unlink(path)
            uploads_module._write_json(
                foreign,
                uploads_module._claim_payload(valid_case.case_id, foreign_token),
            )
        return original_rename(path, target)

    monkeypatch.setattr(Path, "rename", replace_owner_then_rename)
    assert not uploads_module._transition_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        uploads_module.CLAIM_STATUS_ROLLBACK_PENDING,
    )
    assert uploads_module._read_claim_state(
        transaction.claim_path, valid_case.case_id
    ) == (
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )


def test_retest_remove_and_finalize_preserve_replaced_owner(
    tmp_path: Path,
    valid_case: Case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    transaction.final_root.mkdir()
    transaction.published = True
    uploads_module._create_claim(
        transaction.claim_path, valid_case.case_id, transaction.token
    )
    owned = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        transaction.token,
    )
    foreign_token = "foreign-token"
    foreign = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )
    original_unlink = Path.unlink

    def replace_owner_then_unlink(path: Path, *args: object, **kwargs: object) -> None:
        if path == owned:
            original_unlink(path, *args, **kwargs)
            uploads_module._write_json(
                foreign,
                uploads_module._claim_payload(valid_case.case_id, foreign_token),
            )
            return
        original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", replace_owner_then_unlink)
    transaction.finalize()
    assert transaction.final_root.is_dir()
    assert uploads_module._read_claim_state(
        transaction.claim_path, valid_case.case_id
    ) == (
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )


def test_retest_rollback_preserves_new_owner_directory_after_check(
    tmp_path: Path,
    valid_case: Case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    transaction.final_root.mkdir()
    sentinel = transaction.final_root / "new-owner.bin"
    sentinel.write_bytes(b"preserve")
    transaction.published = True
    uploads_module._create_claim(
        transaction.claim_path, valid_case.case_id, transaction.token
    )
    owned = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        transaction.token,
    )
    foreign_token = "foreign-token"
    foreign = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )
    original_rename, original_unlink = Path.rename, Path.unlink

    def replace_owner_then_rename(path: Path, target: Path) -> Path:
        if path == owned:
            original_unlink(path)
            uploads_module._write_json(
                foreign,
                uploads_module._claim_payload(valid_case.case_id, foreign_token),
            )
        return original_rename(path, target)

    monkeypatch.setattr(Path, "rename", replace_owner_then_rename)
    assert transaction.rollback() is False
    assert sentinel.read_bytes() == b"preserve"
    assert uploads_module._read_claim_state(
        transaction.claim_path, valid_case.case_id
    ) == (
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )


def test_retest_rollback_debt_recovery_preserves_new_owner_directory(
    tmp_path: Path,
    valid_case: Case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transaction = _transaction(tmp_path, valid_case)
    transaction.final_root.mkdir()
    sentinel = transaction.final_root / "new-owner.bin"
    sentinel.write_bytes(b"preserve")
    uploads_module._create_claim(
        transaction.claim_path, valid_case.case_id, transaction.token
    )
    assert uploads_module._transition_claim(
        transaction.claim_path,
        valid_case.case_id,
        transaction.token,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        uploads_module.CLAIM_STATUS_ROLLBACK_PENDING,
    )
    owned = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_ROLLBACK_PENDING,
        transaction.token,
    )
    foreign_token = "foreign-token"
    foreign = uploads_module._claim_marker_path(
        transaction.claim_path,
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )
    original_rename, original_unlink = Path.rename, Path.unlink

    def replace_owner_then_rename(path: Path, target: Path) -> Path:
        if path == owned:
            original_unlink(path)
            uploads_module._write_json(
                foreign,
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
        transaction.claim_path, valid_case.case_id
    ) == (
        uploads_module.CLAIM_STATUS_PUBLISHING,
        foreign_token,
    )


@pytest.mark.asyncio
async def test_retest_commit_confirmation_accepts_same_case(
    client: AsyncClient,
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_retest_commit_match", image)
    original_commit = AsyncSession.commit

    async def commit_then_raise(session: AsyncSession) -> None:
        await original_commit(session)
        raise RuntimeError("commit acknowledgement lost")

    monkeypatch.setattr(AsyncSession, "commit", commit_then_raise)
    response = await _upload(client, payload, image)
    assert response.status_code == 201
    assert (
        await client.get("/api/cases/upload_retest_commit_match")
    ).status_code == 200
    assert (data_root / "upload_retest_commit_match" / "image.jpg").is_file()


@pytest.mark.asyncio
async def test_retest_commit_confirmation_rejects_different_case(
    app: FastAPI,
    client: AsyncClient,
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = _image_bytes()
    case_id = "upload_retest_commit_conflict"
    payload = _case_payload(case_id, image)
    conflicting_payload = json.loads(json.dumps(payload))
    conflicting_payload["post"]["content"] = "其他事务的不同内容"  # type: ignore[index]
    conflicting_case = Case.model_validate(conflicting_payload)
    original_commit = AsyncSession.commit
    injected = False

    async def commit_other_case_then_raise(session: AsyncSession) -> None:
        nonlocal injected
        if injected:
            await original_commit(session)
            return
        injected = True
        await session.rollback()
        async with app.state.database.session_factory() as other:
            await create_case(other, conflicting_case)
            await original_commit(other)
        raise RuntimeError("commit acknowledgement lost after competing write")

    monkeypatch.setattr(AsyncSession, "commit", commit_other_case_then_raise)
    response = await _upload(client, payload, image)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DATABASE_COMMIT_CONFLICT"
    stored = await client.get(f"/api/cases/{case_id}")
    assert stored.status_code == 200
    assert stored.json()["post"]["content"] == "其他事务的不同内容"
    assert not (data_root / case_id).exists()
