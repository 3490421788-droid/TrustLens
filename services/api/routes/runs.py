"""Run 状态和 Report 读取接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from services.api.artifact_files import read_artifact
from services.api.errors import ApiError
from services.api.repositories import get_evidence_for_run, get_report_for_run, get_run
from src.schemas import Evidence, Report, Run

from .cases import get_session

router = APIRouter(prefix="/api/runs", tags=["runs"])


@router.get("/{run_id}", response_model=Run)
async def get_run_endpoint(
    run_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Run:
    run = await get_run(session, run_id)
    if run is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "RUN_NOT_FOUND",
            f"run {run_id} was not found",
        )
    return run


@router.get("/{run_id}/report", response_model=Report)
async def get_report_endpoint(
    run_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Report:
    run = await get_run(session, run_id)
    if run is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "RUN_NOT_FOUND",
            f"run {run_id} was not found",
        )
    report = await get_report_for_run(session, run_id)
    if report is None:
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "REPORT_NOT_READY",
            f"report for run {run_id} is not ready",
        )
    return report


@router.get("/{run_id}/evidence", response_model=list[Evidence])
async def get_evidence_endpoint(
    run_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[Evidence]:
    run = await get_run(session, run_id)
    if run is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "RUN_NOT_FOUND",
            f"run {run_id} was not found",
        )
    return list(await get_evidence_for_run(session, run_id))


@router.get("/{run_id}/artifacts/{evidence_id}/{artifact_id}", response_class=Response)
async def get_artifact_endpoint(
    run_id: str,
    evidence_id: str,
    artifact_id: str,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Response:
    run = await get_run(session, run_id)
    if run is None:
        raise ApiError(404, "RUN_NOT_FOUND", "run was not found")
    evidence = next(
        (
            item
            for item in await get_evidence_for_run(session, run_id)
            if item.evidence_id == evidence_id
            and item.run_id == run_id
            and item.case_id == run.case_id
        ),
        None,
    )
    artifact = (
        next(
            (
                item
                for item in evidence.provenance.artifacts
                if item.artifact_id == artifact_id
            ),
            None,
        )
        if evidence is not None
        else None
    )
    if artifact is None:
        raise ApiError(404, "ARTIFACT_NOT_FOUND", "attachment was not found")
    payload = await run_in_threadpool(
        read_artifact, request.app.state.settings.artifact_root, artifact
    )
    return Response(
        payload,
        media_type=artifact.media_type,
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
            "Content-Disposition": "inline"
            if artifact.media_type.startswith("image/")
            else "attachment",
        },
    )
