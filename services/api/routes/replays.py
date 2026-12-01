"""Read-only API for a hash-verified pre-run snapshot."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status

from services.api.errors import ApiError
from src.demo.replay import ReplayCatalog, ReplayValidationError, VerifiedReplay

router = APIRouter(prefix="/api/replays", tags=["replays"])


def get_replay_catalog(request: Request) -> ReplayCatalog:
    return request.app.state.replay_catalog


def _translate(error: ReplayValidationError) -> ApiError:
    status_code = (
        status.HTTP_404_NOT_FOUND
        if error.code in {"REPLAY_NOT_FOUND", "REPLAY_ARTIFACT_NOT_FOUND"}
        else status.HTTP_409_CONFLICT
    )
    return ApiError(status_code, error.code, "预跑快照不可用或完整性校验失败")


def _verified(
    catalog: Annotated[ReplayCatalog, Depends(get_replay_catalog)],
    run_id: str | None = None,
) -> VerifiedReplay:
    try:
        replay = catalog.require_replay(run_id)
        replay.verify_integrity()
        return replay
    except ReplayValidationError as exc:
        raise _translate(exc) from exc


@router.get("")
def list_replays(
    catalog: Annotated[ReplayCatalog, Depends(get_replay_catalog)],
) -> dict[str, Any]:
    if catalog.replay is None and catalog.error_code is None:
        return {"status": "disabled", "items": []}
    replay = _verified(catalog)
    return {"status": "ready", "items": [replay.summary()]}


@router.get("/{run_id}")
def get_replay(
    run_id: str,
    catalog: Annotated[ReplayCatalog, Depends(get_replay_catalog)],
) -> dict[str, Any]:
    return _verified(catalog, run_id).payload()


@router.get("/{run_id}/artifacts/{evidence_id}/{artifact_id}")
def get_replay_artifact(
    run_id: str,
    evidence_id: str,
    artifact_id: str,
    catalog: Annotated[ReplayCatalog, Depends(get_replay_catalog)],
) -> Response:
    replay = _verified(catalog, run_id)
    try:
        artifact, payload = replay.artifact_payload(evidence_id, artifact_id)
    except ReplayValidationError as exc:
        raise _translate(exc) from exc
    disposition = "inline" if artifact.media_type.startswith("image/") else "attachment"
    return Response(
        payload,
        media_type=artifact.media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'{disposition}; filename="{artifact.path.name}"',
            "Content-Security-Policy": "sandbox",
            "X-Content-Type-Options": "nosniff",
        },
    )
