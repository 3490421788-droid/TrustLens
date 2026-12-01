from __future__ import annotations

import hashlib
import io
import json
import stat
import zipfile
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import ExifTags, Image
from sqlalchemy.ext.asyncio import AsyncSession

from services.api.repositories import create_case
from services.api.uploads import CLAIM_ROOT_NAME, CaseUploadTransaction
from src.schemas import Case


def _image_bytes(
    *,
    image_format: str = "PNG",
    size: tuple[int, int] = (16, 12),
    artist: str | None = None,
    maker_note: bool = False,
) -> bytes:
    output = io.BytesIO()
    image = Image.new("RGB", size, (31, 117, 191))
    exif = Image.Exif()
    if artist is not None:
        exif[315] = artist
    if maker_note:
        nested = exif.get_ifd(ExifTags.IFD.Exif)
        nested[37500] = b"private-maker-note"
    image.save(output, format=image_format, exif=exif)
    return output.getvalue()


def _case_payload(
    case_id: str,
    images: dict[str, bytes],
) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "case_id": case_id,
        "source_type": "user_upload",
        "post": {
            "content": "连续使用7天，细纹全部消失……",
            "images": [
                {
                    "image_id": f"img_{index:02d}",
                    "path": path,
                    "role": "before" if index == 1 else "after",
                    "sha256": hashlib.sha256(payload).hexdigest(),
                }
                for index, (path, payload) in enumerate(images.items(), start=1)
            ],
        },
        "comments": [],
        "metadata": {
            "platform": "synthetic",
            "product_name": None,
            "ingested_at": "2026-08-10T12:00:00+08:00",
        },
    }


def _zip_bytes(entries: list[tuple[str | zipfile.ZipInfo, bytes]]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, payload in entries:
            archive.writestr(name, payload)
    return output.getvalue()


async def _upload_direct(
    client: AsyncClient,
    case_payload: dict[str, object],
    images: dict[str, bytes],
):
    return await client.post(
        "/api/cases/upload",
        data={"case_json": json.dumps(case_payload, ensure_ascii=False)},
        files=[
            ("files", (path, payload, "application/octet-stream"))
            for path, payload in images.items()
        ],
    )


@pytest.mark.asyncio
async def test_direct_images_are_verified_and_published_atomically(
    client: AsyncClient,
    data_root: Path,
) -> None:
    images = {
        "before.png": _image_bytes(),
        "after.jpg": _image_bytes(image_format="JPEG"),
    }
    payload = _case_payload("upload_direct_001", images)

    response = await _upload_direct(client, payload, images)

    assert response.status_code == 201
    assert response.json() == payload
    case_root = data_root / "upload_direct_001"
    assert (case_root / "before.png").read_bytes() == images["before.png"]
    assert (case_root / "after.jpg").read_bytes() == images["after.jpg"]
    manifest = json.loads((case_root / "upload_manifest.json").read_text("utf-8"))
    assert [item["path"] for item in manifest["images"]] == [
        "after.jpg",
        "before.png",
    ]
    assert manifest["privacy_check"] == "passed"
    assert not list(data_root.glob(".upload-*"))
    assert (await client.get("/api/cases/upload_direct_001")).status_code == 200
    served_image = await client.get("/dataset/upload_direct_001/before.png")
    assert served_image.status_code == 200
    assert served_image.content == images["before.png"]
    assert (
        await client.get("/dataset/upload_direct_001/.trustlens-upload-claim.json")
    ).status_code == 404


@pytest.mark.asyncio
async def test_zip_package_with_root_case_json_is_published(
    client: AsyncClient,
    data_root: Path,
) -> None:
    images = {
        "images/before.png": _image_bytes(),
        "images/after.png": _image_bytes(size=(18, 14)),
    }
    payload = _case_payload("upload_zip_001", images)
    archive = _zip_bytes(
        [("case.json", json.dumps(payload).encode())] + list(images.items())
    )

    response = await client.post(
        "/api/cases/upload",
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 201
    assert response.json() == payload
    case_root = data_root / "upload_zip_001"
    assert (case_root / "images/before.png").read_bytes() == images["images/before.png"]
    assert not list(data_root.glob(".upload-*"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("unsafe_name", "error_code"),
    [
        ("../escape.png", "UPLOAD_PATH_UNSAFE"),
        ("C:/escape.png", "UPLOAD_PATH_UNSAFE"),
        ("images/trailing. ", "UPLOAD_PATH_UNSAFE"),
        ("images/CON.png", "UPLOAD_PATH_UNSAFE"),
    ],
)
async def test_zip_unsafe_paths_are_rejected_before_extraction(
    client: AsyncClient,
    data_root: Path,
    tmp_path: Path,
    unsafe_name: str,
    error_code: str,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_bad_path", {"image.png": image})
    archive = _zip_bytes(
        [
            ("case.json", json.dumps(payload).encode()),
            ("image.png", image),
            (unsafe_name, image),
        ]
    )

    response = await client.post(
        "/api/cases/upload",
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == error_code
    assert not (tmp_path / "escape.png").exists()
    assert not (data_root / "upload_bad_path").exists()
    assert not list(data_root.glob(".upload-*"))


@pytest.mark.asyncio
async def test_zip_symlink_member_is_rejected(
    client: AsyncClient,
    data_root: Path,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_symlink", {"image.png": image})
    link = zipfile.ZipInfo("linked.png")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    archive = _zip_bytes(
        [
            ("case.json", json.dumps(payload).encode()),
            ("image.png", image),
            (link, b"image.png"),
        ]
    )

    response = await client.post(
        "/api/cases/upload",
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UPLOAD_PATH_UNSAFE"
    assert not (data_root / "upload_symlink").exists()


@pytest.mark.asyncio
async def test_zip_case_insensitive_duplicate_member_is_rejected(
    client: AsyncClient,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_duplicate", {"image.png": image})
    archive = _zip_bytes(
        [
            ("case.json", json.dumps(payload).encode()),
            ("image.png", image),
            ("IMAGE.PNG", image),
        ]
    )

    response = await client.post(
        "/api/cases/upload",
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UPLOAD_PATH_UNSAFE"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "archive_path",
    ["images/./x.png", "images//x.png", "images/sub/../x.png"],
)
async def test_zip_dot_and_duplicate_separator_alias_is_rejected(
    client: AsyncClient,
    archive_path: str,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_path_alias", {"images/x.png": image})
    archive = _zip_bytes(
        [
            ("case.json", json.dumps(payload).encode()),
            (archive_path, image),
        ]
    )

    response = await client.post(
        "/api/cases/upload",
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UPLOAD_PATH_UNSAFE"


@pytest.mark.asyncio
async def test_zip_unreferenced_hidden_payload_is_rejected(
    client: AsyncClient,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_extra", {"image.png": image})
    archive = _zip_bytes(
        [
            ("case.json", json.dumps(payload).encode()),
            ("image.png", image),
            ("private.txt", b"secret"),
        ]
    )

    response = await client.post(
        "/api/cases/upload",
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UPLOAD_FILE_SET_MISMATCH"


@pytest.mark.asyncio
async def test_zip_unreferenced_empty_directory_is_rejected(
    client: AsyncClient,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_extra_dir", {"image.png": image})
    archive = _zip_bytes(
        [
            ("case.json", json.dumps(payload).encode()),
            ("image.png", image),
            ("private/", b""),
        ]
    )

    response = await client.post(
        "/api/cases/upload",
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UPLOAD_FILE_SET_MISMATCH"


@pytest.mark.asyncio
async def test_zip_high_compression_ratio_is_rejected_before_extraction(
    client: AsyncClient,
    data_root: Path,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_zip_bomb", {"image.png": image})
    archive = _zip_bytes(
        [
            ("case.json", json.dumps(payload).encode()),
            ("image.png", image),
            ("padding.bin", b"0" * 200_000),
        ]
    )

    response = await client.post(
        "/api/cases/upload",
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "UPLOAD_LIMIT_EXCEEDED"
    assert not (data_root / "upload_zip_bomb").exists()


@pytest.mark.asyncio
async def test_direct_image_hash_mismatch_is_rejected(
    client: AsyncClient,
    data_root: Path,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_hash_bad", {"image.png": image})
    post = payload["post"]
    assert isinstance(post, dict)
    image_records = post["images"]
    assert isinstance(image_records, list)
    image_records[0]["sha256"] = "0" * 64

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INPUT_HASH_MISMATCH"
    assert not (data_root / "upload_hash_bad").exists()


@pytest.mark.asyncio
async def test_direct_filename_path_traversal_is_rejected(
    client: AsyncClient,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_direct_path", {"image.png": image})

    response = await client.post(
        "/api/cases/upload",
        data={"case_json": json.dumps(payload)},
        files={"files": ("../image.png", image, "image/png")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UPLOAD_PATH_UNSAFE"


@pytest.mark.asyncio
async def test_invalid_image_bytes_are_rejected(
    client: AsyncClient,
) -> None:
    image = b"not-an-image"
    payload = _case_payload("upload_decode_bad", {"image.png": image})

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UPLOAD_IMAGE_INVALID"


@pytest.mark.asyncio
async def test_image_extension_must_match_decoded_format(
    client: AsyncClient,
) -> None:
    image = _image_bytes(image_format="JPEG")
    payload = _case_payload("upload_disguised", {"image.png": image})

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "UPLOAD_TYPE_MISMATCH"


@pytest.mark.asyncio
async def test_image_pixel_limit_is_enforced(
    client: AsyncClient,
) -> None:
    image = _image_bytes(size=(40, 40))
    payload = _case_payload("upload_pixels", {"image.png": image})

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "UPLOAD_LIMIT_EXCEEDED"


@pytest.mark.asyncio
async def test_sensitive_exif_is_rejected_without_rewriting_input(
    client: AsyncClient,
    data_root: Path,
) -> None:
    image = _image_bytes(image_format="JPEG", artist="Alice")
    payload = _case_payload("upload_private_exif", {"image.jpg": image})

    response = await _upload_direct(client, payload, {"image.jpg": image})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == ("IMAGE_PRIVACY_METADATA_DETECTED")
    assert not (data_root / "upload_private_exif").exists()


@pytest.mark.asyncio
async def test_nested_maker_note_exif_is_rejected(
    client: AsyncClient,
) -> None:
    image = _image_bytes(image_format="JPEG", maker_note=True)
    payload = _case_payload("upload_nested_exif", {"image.jpg": image})

    response = await _upload_direct(client, payload, {"image.jpg": image})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == ("IMAGE_PRIVACY_METADATA_DETECTED")


@pytest.mark.asyncio
async def test_existing_case_directory_is_never_overwritten(
    client: AsyncClient,
    data_root: Path,
) -> None:
    existing_root = data_root / "upload_existing"
    existing_root.mkdir(parents=True)
    sentinel = existing_root / "sentinel.bin"
    sentinel.write_bytes(b"preserve-me")
    image = _image_bytes()
    payload = _case_payload("upload_existing", {"image.png": image})

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CASE_STORAGE_ALREADY_EXISTS"
    assert sentinel.read_bytes() == b"preserve-me"


@pytest.mark.asyncio
async def test_database_conflict_does_not_publish_files(
    client: AsyncClient,
    data_root: Path,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_db_conflict", {"image.png": image})
    assert (await client.post("/api/cases", json=payload)).status_code == 201

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CASE_ALREADY_EXISTS"
    assert not (data_root / "upload_db_conflict").exists()
    assert not list(data_root.glob(".upload-*"))


@pytest.mark.asyncio
async def test_database_commit_failure_rolls_back_owned_directory(
    client: AsyncClient,
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_commit_failure", {"image.png": image})

    async def fail_commit(_session: AsyncSession) -> None:
        raise RuntimeError("forced commit failure")

    monkeypatch.setattr(AsyncSession, "commit", fail_commit)

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_COMMIT_FAILED"
    assert not (data_root / "upload_commit_failure").exists()
    assert (await client.get("/api/cases/upload_commit_failure")).status_code == 404
    assert not list(data_root.glob(".upload-*"))


@pytest.mark.asyncio
async def test_commit_success_then_exception_is_confirmed_and_preserved(
    client: AsyncClient,
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_commit_then_raise", {"image.png": image})
    original_commit = AsyncSession.commit

    async def commit_then_raise(session: AsyncSession) -> None:
        await original_commit(session)
        raise RuntimeError("post-commit reporting failure")

    monkeypatch.setattr(AsyncSession, "commit", commit_then_raise)

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 201
    assert (data_root / "upload_commit_then_raise/image.png").exists()
    assert (await client.get("/api/cases/upload_commit_then_raise")).status_code == 200


@pytest.mark.asyncio
async def test_commit_confirmation_rejects_different_case_with_same_id(
    app: FastAPI,
    client: AsyncClient,
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = _image_bytes()
    case_id = "upload_commit_identity_conflict"
    payload = _case_payload(case_id, {"image.png": image})
    conflicting_payload = json.loads(json.dumps(payload))
    conflicting_payload["post"]["content"] = "另一个事务写入的不同 Case"
    conflicting_case = Case.model_validate(conflicting_payload)
    original_commit = AsyncSession.commit
    injected = False

    async def commit_conflicting_case_then_raise(session: AsyncSession) -> None:
        nonlocal injected
        if injected:
            await original_commit(session)
            return
        injected = True
        await session.rollback()
        async with app.state.database.session_factory() as other_session:
            await create_case(other_session, conflicting_case)
            await original_commit(other_session)
        raise RuntimeError("commit acknowledgement lost after competing write")

    monkeypatch.setattr(AsyncSession, "commit", commit_conflicting_case_then_raise)

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DATABASE_COMMIT_CONFLICT"
    stored = await client.get(f"/api/cases/{case_id}")
    assert stored.status_code == 200
    assert stored.json()["post"]["content"] == "另一个事务写入的不同 Case"
    assert not (data_root / case_id).exists()


@pytest.mark.asyncio
async def test_claim_cleanup_failure_never_exposes_token_through_dataset(
    client: AsyncClient,
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_private_claim", {"image.png": image})
    original_unlink = Path.unlink

    def fail_claim_cleanup(path: Path, *args: object, **kwargs: object) -> None:
        if (
            path.parent.parent.name == CLAIM_ROOT_NAME
            and path.parent.name == "upload_private_claim.claim"
        ):
            raise OSError("forced claim cleanup failure")
        original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", fail_claim_cleanup)

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 201
    assert (data_root.parent / CLAIM_ROOT_NAME / "upload_private_claim.claim").exists()
    exposed = await client.get(
        "/dataset/upload_private_claim/.trustlens-upload-claim.json"
    )
    assert exposed.status_code == 404


@pytest.mark.asyncio
async def test_mutation_before_publish_is_rejected_and_rolled_back(
    client: AsyncClient,
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_mutation", {"image.png": image})
    original_publish = CaseUploadTransaction.publish

    def mutate_then_publish(transaction: CaseUploadTransaction) -> None:
        (transaction.payload_root / "image.png").write_bytes(b"tampered")
        original_publish(transaction)

    monkeypatch.setattr(CaseUploadTransaction, "publish", mutate_then_publish)

    response = await _upload_direct(client, payload, {"image.png": image})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "UPLOAD_INTEGRITY_MISMATCH"
    assert not (data_root / "upload_mutation").exists()
    assert (await client.get("/api/cases/upload_mutation")).status_code == 404


@pytest.mark.asyncio
async def test_failed_rollback_creates_debt_that_next_upload_can_recover(
    client: AsyncClient,
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import services.api.uploads as upload_module

    image = _image_bytes()
    payload = _case_payload("upload_cleanup_retry", {"image.png": image})
    original_publish = CaseUploadTransaction.publish
    original_rmtree = upload_module.shutil.rmtree

    def mutate_then_publish(transaction: CaseUploadTransaction) -> None:
        original_publish(transaction)
        (transaction.final_root / "image.png").write_bytes(b"tampered")

    def fail_target_cleanup(path: Path, *args: object, **kwargs: object) -> None:
        if Path(path).name == "upload_cleanup_retry":
            raise OSError("forced cleanup failure")
        original_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(CaseUploadTransaction, "publish", mutate_then_publish)
    monkeypatch.setattr(upload_module.shutil, "rmtree", fail_target_cleanup)
    first = await _upload_direct(client, payload, {"image.png": image})
    assert first.status_code == 409
    assert (data_root / "upload_cleanup_retry").exists()

    monkeypatch.setattr(CaseUploadTransaction, "publish", original_publish)
    monkeypatch.setattr(upload_module.shutil, "rmtree", original_rmtree)
    second = await _upload_direct(client, payload, {"image.png": image})

    assert second.status_code == 201
    assert not (
        data_root.parent / CLAIM_ROOT_NAME / "upload_cleanup_retry.claim"
    ).exists()


@pytest.mark.asyncio
async def test_mixed_zip_and_direct_mode_is_rejected(client: AsyncClient) -> None:
    image = _image_bytes()
    payload = _case_payload("upload_mixed", {"image.png": image})
    archive = _zip_bytes(
        [("case.json", json.dumps(payload).encode()), ("image.png", image)]
    )

    response = await client.post(
        "/api/cases/upload",
        data={"case_json": json.dumps(payload)},
        files={"files": ("case.zip", archive, "application/zip")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "UPLOAD_MODE_INVALID"
