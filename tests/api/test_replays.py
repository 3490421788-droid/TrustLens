from __future__ import annotations

import hashlib
import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from scripts.build_int_m2_run_handoff import build_handoff
from services.api.app import create_app
from services.api.config import ApiSettings
from src.demo.replay import VerifiedReplay
from tests.unit.evaluation.test_readiness import _write_snapshot


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _handoff(
    tmp_path: Path,
    *,
    artifact_payload: bytes = b'{"source":"real-model"}\n',
    artifact_name: str = "raw.json",
    media_type: str = "application/json",
) -> Path:
    artifact = tmp_path / "artifacts" / artifact_name
    artifact.parent.mkdir()
    artifact.write_bytes(artifact_payload)
    snapshot = _write_snapshot(tmp_path, artifact_hash=_sha256(artifact))
    payload = json.loads(snapshot.read_text(encoding="utf-8"))
    payload["schema_version"] = "real_analysis_snapshot_1.0"
    artifact_contract = payload["evidence"][0]["provenance"]["artifacts"][0]
    artifact_contract["path"] = f"artifacts/{artifact_name}"
    artifact_contract["media_type"] = media_type
    snapshot.write_text(json.dumps(payload), encoding="utf-8")
    output = tmp_path / "private_handoff"
    build_handoff(snapshot, tmp_path, output, expected_artifact_count=1)
    return output


@pytest_asyncio.fixture
async def replay_app(tmp_path: Path, data_root: Path) -> AsyncIterator[FastAPI]:
    root = _handoff(tmp_path)
    app = create_app(
        ApiSettings(
            database_url=f"sqlite+aiosqlite:///{(tmp_path / 'replay.db').as_posix()}",
            data_root=data_root,
            replay_root=root,
        )
    )
    async with app.router.lifespan_context(app):
        yield app


@pytest_asyncio.fixture
async def replay_client(replay_app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=replay_app), base_url="http://test"
    ) as client:
        yield client


@pytest.mark.asyncio
async def test_lists_and_repeats_verified_read_only_replay(
    replay_client: AsyncClient,
) -> None:
    listing = await replay_client.get("/api/replays")
    first = await replay_client.get("/api/replays/run_001")
    second = await replay_client.get("/api/replays/run_001")

    assert listing.status_code == 200
    assert listing.json()["items"][0]["label"] == "预跑真实快照，不是现场推理"
    assert first.status_code == 200
    assert first.json() == second.json()
    assert first.json()["run"]["runtime_profile"] == "local_fallback"
    assert first.json()["evidence"][0]["producer"]["role"] != "demo_fixture"


@pytest.mark.asyncio
async def test_serves_only_declared_artifact_with_security_headers(
    replay_client: AsyncClient,
) -> None:
    response = await replay_client.get("/api/replays/run_001/artifacts/ev_001/raw")
    missing = await replay_client.get(
        "/api/replays/run_001/artifacts/ev_001/not_declared"
    )

    assert response.status_code == 200
    assert response.json() == {"source": "real-model"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "REPLAY_ARTIFACT_NOT_FOUND"


@pytest.mark.asyncio
async def test_runtime_tamper_is_rejected_after_startup(
    replay_app: FastAPI, replay_client: AsyncClient
) -> None:
    replay = replay_app.state.replay_catalog.replay
    assert replay is not None
    next(iter(replay.artifacts.values())).path.write_bytes(b"tampered")

    response = await replay_client.get("/api/replays/run_001")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "REPLAY_ARTIFACT_HASH_MISMATCH"


@pytest.mark.asyncio
async def test_serves_the_exact_bytes_that_passed_the_final_hash_check(
    replay_app: FastAPI,
    replay_client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = VerifiedReplay.artifact_payload

    def mutate_after_final_read(
        self: VerifiedReplay, evidence_id: str, artifact_id: str
    ) -> tuple[object, bytes]:
        artifact, payload = original(self, evidence_id, artifact_id)
        artifact.path.write_bytes(b"tampered-after-final-read")
        return artifact, payload

    monkeypatch.setattr(VerifiedReplay, "artifact_payload", mutate_after_final_read)

    response = await replay_client.get("/api/replays/run_001/artifacts/ev_001/raw")

    assert response.status_code == 200
    assert response.json() == {"source": "real-model"}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("artifact_payload", "artifact_name", "media_type", "error_code"),
    [
        (
            b"not-json",
            "raw.json",
            "application/json",
            "REPLAY_ARTIFACT_CONTENT_INVALID",
        ),
        (
            b'{"authorization":"Bearer hidden-token"}',
            "raw.json",
            "application/json",
            "REPLAY_ARTIFACT_PRIVACY_CHECK_FAILED",
        ),
        (
            b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
            "plot.svg",
            "image/svg+xml",
            "REPLAY_ARTIFACT_CONTENT_INVALID",
        ),
        (
            b'{"source":"mislabeled"}',
            "mask.png",
            "image/png",
            "REPLAY_ARTIFACT_CONTENT_INVALID",
        ),
    ],
)
async def test_invalid_artifact_content_is_rejected_before_listing(
    tmp_path: Path,
    data_root: Path,
    artifact_payload: bytes,
    artifact_name: str,
    media_type: str,
    error_code: str,
) -> None:
    root = _handoff(
        tmp_path,
        artifact_payload=artifact_payload,
        artifact_name=artifact_name,
        media_type=media_type,
    )
    app = create_app(
        ApiSettings(
            database_url=f"sqlite+aiosqlite:///{(tmp_path / 'invalid-artifact.db').as_posix()}",
            data_root=data_root,
            replay_root=root,
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.get("/api/replays")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == error_code
    assert "hidden-token" not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize("mutation", ["snapshot", "privacy", "extra_member"])
async def test_invalid_source_never_exposes_snapshot(
    tmp_path: Path, data_root: Path, mutation: str
) -> None:
    root = _handoff(tmp_path)
    manifest_path = root / "manifest.json"
    snapshot_path = root / "snapshot.json"
    if mutation == "snapshot":
        snapshot_path.write_bytes(snapshot_path.read_bytes() + b" ")
    elif mutation == "privacy":
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        snapshot["report"]["limitations"] = [r"private path C:\secret\run"]
        snapshot_path.write_text(json.dumps(snapshot), encoding="utf-8")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["snapshot_sha256"] = _sha256(snapshot_path)
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    else:
        (root / "unexpected.txt").write_text("unexpected", encoding="utf-8")
    app = create_app(
        ApiSettings(
            database_url=f"sqlite+aiosqlite:///{(tmp_path / 'invalid.db').as_posix()}",
            data_root=data_root,
            replay_root=root,
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.get("/api/replays")

    assert response.status_code == 409
    assert response.json()["error"]["code"].startswith("REPLAY_")
    assert "secret" not in response.text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "mutation",
    [
        "legal",
        "accepted_single",
        "other_skipped",
        "face_failed",
        "fallback",
        "fake_face_evidence",
        "wrong_reason",
        "retried",
        "dependent_retried",
    ],
)
async def test_replay_accepts_only_legal_face_skip(
    tmp_path: Path, data_root: Path, mutation: str
) -> None:
    root = _handoff(tmp_path)
    snapshot_path = root / "snapshot.json"
    payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
    face = {
        "module_name": "mediapipe_face",
        "status": "skipped",
        "started_at": None,
        "finished_at": None,
        "duration_ms": None,
        "retry_count": 0,
        "timeout_ms": 1000,
        "model_profile": "not_applicable_single_image",
        "failure_code": "FACE_PAIR_REQUIRED",
        "fallback_used": False,
        "is_precomputed": False,
        "output_evidence_ids": [],
    }
    if mutation == "other_skipped":
        face["module_name"] = "ppocr_v6"
    elif mutation == "accepted_single":
        face["failure_code"] = "FACE_PAIR_NOT_APPLICABLE"
    elif mutation == "wrong_reason":
        face["failure_code"] = "MODEL_NOT_AVAILABLE"
    elif mutation == "retried":
        face["retry_count"] = 1
    elif mutation == "face_failed":
        face["status"] = "failed"
    elif mutation == "fallback":
        face["fallback_used"] = True
    elif mutation == "fake_face_evidence":
        payload["evidence"][0]["producer"]["method"] = "mediapipe_alignment_v1"
    payload["run"]["modules"].append(face)
    if mutation in {"legal", "dependent_retried"}:
        payload["run"]["modules"].append(
            {
                **face,
                "module_name": "cross_modal",
                "failure_code": "UPSTREAM_FACE_UNAVAILABLE",
                "retry_count": 1 if mutation == "dependent_retried" else 0,
            }
        )
    snapshot_path.write_text(json.dumps(payload), encoding="utf-8")
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["snapshot_sha256"] = _sha256(snapshot_path)
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    app = create_app(
        ApiSettings(
            database_url=f"sqlite+aiosqlite:///{(tmp_path / 'skip.db').as_posix()}",
            data_root=data_root,
            replay_root=root,
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.get("/api/replays/run_001")
        assert response.status_code == (
            200 if mutation in {"legal", "accepted_single"} else 409
        )
        if mutation in {"legal", "accepted_single"}:
            assert response.json()["run"]["modules"][1]["status"] == "skipped"
            assert (
                await client.get("/api/replays/run_001/artifacts/ev_001/raw")
            ).status_code == 200
