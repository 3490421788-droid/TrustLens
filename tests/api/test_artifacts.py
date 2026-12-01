from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from PIL import Image

from services.api import artifact_files
from services.api.fixture_analysis import build_fixture_analysis
from services.api.repositories import create_case, save_analysis
from src.schemas import Case, Evidence


async def seed_attachment(
    app: FastAPI, case: Case, root: Path
) -> tuple[str, str, Path, bytes]:
    output = BytesIO()
    Image.new("L", (8, 8), 127).save(output, "PNG")
    payload = output.getvalue()
    path = root / "artifacts" / "mask.png"
    path.parent.mkdir()
    path.write_bytes(payload)
    app.state.settings.artifact_root = root
    run, evidence, report = build_fixture_analysis(case, now=datetime.now(timezone.utc))
    value = evidence[0].model_dump(mode="json")
    value["provenance"]["artifacts"] = [
        {
            "artifact_id": "mask",
            "kind": "mask",
            "path": "artifacts/mask.png",
            "sha256": sha256(payload).hexdigest(),
            "media_type": "image/png",
        }
    ]
    value["localization"]["mask_artifact_id"] = "mask"
    async with app.state.database.session_factory() as session:
        await create_case(session, case)
        await save_analysis(session, run, (Evidence.model_validate(value),), report)
        await session.commit()
    return run.run_id, evidence[0].evidence_id, path, payload


@pytest.mark.asyncio
async def test_attachment_is_bound_to_run_and_evidence_and_hash_checked(
    app: FastAPI, client: AsyncClient, valid_case: Case, tmp_path: Path
) -> None:
    run, evidence, path, payload = await seed_attachment(app, valid_case, tmp_path)
    url = f"/api/runs/{run}/artifacts/{evidence}/mask"
    response = await client.get(url)
    assert response.status_code == 200
    assert response.content == payload
    assert response.headers["content-type"] == "image/png"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    for wrong_url in (
        f"/api/runs/missing/artifacts/{evidence}/mask",
        f"/api/runs/{run}/artifacts/other/mask",
        f"/api/runs/{run}/artifacts/{evidence}/undeclared",
    ):
        assert (await client.get(wrong_url)).status_code == 404
    path.write_bytes(b"changed")
    changed = await client.get(url)
    assert changed.status_code == 409
    assert changed.json()["error"]["code"] == "ARTIFACT_HASH_MISMATCH"
    path.unlink()
    assert (await client.get(url)).status_code == 404


@pytest.mark.asyncio
async def test_attachment_limit_and_mislabeled_content_are_rejected(
    app: FastAPI,
    client: AsyncClient,
    valid_case: Case,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run, evidence, path, _ = await seed_attachment(app, valid_case, tmp_path)
    url = f"/api/runs/{run}/artifacts/{evidence}/mask"
    monkeypatch.setattr(artifact_files, "MAX_ARTIFACT_BYTES", 1)
    assert (await client.get(url)).status_code == 413
    monkeypatch.setattr(artifact_files, "MAX_ARTIFACT_BYTES", 1024)
    path.write_bytes(b"not an image")
    from services.api.errors import ApiError
    from src.schemas.evidence import Artifact

    artifact = Artifact.model_validate(
        {
            "artifact_id": "mask",
            "kind": "mask",
            "path": "artifacts/mask.png",
            "sha256": sha256(path.read_bytes()).hexdigest(),
            "media_type": "image/png",
        }
    )
    with pytest.raises(ApiError) as error:
        artifact_files.read_artifact(tmp_path, artifact)
    assert error.value.code == "ARTIFACT_CONTENT_INVALID"


@pytest.mark.asyncio
async def test_attachment_rejects_linked_directories(
    app: FastAPI, client: AsyncClient, valid_case: Case, tmp_path: Path
) -> None:
    from tests.api.test_real_analysis import _create_directory_link

    run, evidence, path, _ = await seed_attachment(app, valid_case, tmp_path)
    directory = path.parent
    outside = tmp_path / "elsewhere"
    directory.rename(outside)
    _create_directory_link(directory, outside)
    assert (
        await client.get(f"/api/runs/{run}/artifacts/{evidence}/mask")
    ).status_code == 404
