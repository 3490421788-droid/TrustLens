"""Case 创建和读取接口。"""

import asyncio
import logging
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from services.api.errors import ApiError
from services.api.real_analysis import RealAnalysisError
from services.api.repositories import (
    AnalysisConflictError,
    CaseAlreadyExistsError,
    create_case,
    get_case,
    get_evidence_for_run,
    get_report_for_run,
    get_run,
    save_analysis,
)
from services.api.uploads import CaseUploadTransaction, UploadError
from src.schemas import Case, Evidence, Report, Run

from ..fixture_analysis import build_fixture_analysis

router = APIRouter(prefix="/api/cases", tags=["cases"])
LOGGER = logging.getLogger(__name__)

COMMIT_CONFIRM_MATCH = "match"
COMMIT_CONFIRM_MISSING = "missing"
COMMIT_CONFIRM_CONFLICT = "conflict"


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.database.session_factory() as session:
        yield session


@router.post("", response_model=Case, status_code=status.HTTP_201_CREATED)
async def create_case_endpoint(
    case: Case,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Case:
    try:
        await create_case(session, case)
        await session.commit()
    except CaseAlreadyExistsError as exc:
        await session.rollback()
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "CASE_ALREADY_EXISTS",
            str(exc),
        ) from exc
    return case


@router.post("/upload", response_model=Case, status_code=status.HTTP_201_CREATED)
async def upload_case_endpoint(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    files: Annotated[list[UploadFile], File(description="ZIP 或 1—6 个图片文件")],
    case_json: Annotated[
        str | None,
        Form(description="直接图片模式所需的 Case JSON"),
    ] = None,
) -> Case:
    try:
        transaction = await CaseUploadTransaction.prepare(
            request.app.state.settings,
            files,
            case_json,
        )
    except UploadError as exc:
        raise ApiError(exc.status_code, exc.code, exc.message) from exc
    finally:
        for upload in files:
            await upload.close()

    commit_started = False
    try:
        await create_case(session, transaction.case)
        transaction.verify_integrity(transaction.payload_root)
        transaction.publish()
        transaction.verify_integrity(transaction.final_root)
        commit_started = True
        await session.commit()
    except CaseAlreadyExistsError as exc:
        await session.rollback()
        await asyncio.to_thread(transaction.rollback)
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "CASE_ALREADY_EXISTS",
            str(exc),
        ) from exc
    except UploadError as exc:
        await session.rollback()
        await asyncio.to_thread(transaction.rollback)
        raise ApiError(exc.status_code, exc.code, exc.message) from exc
    except Exception as exc:
        if commit_started:
            confirmation = await _confirm_case_persisted(request, transaction.case)
            if confirmation == COMMIT_CONFIRM_MATCH:
                try:
                    transaction.verify_integrity(transaction.final_root)
                except UploadError as integrity_error:
                    transaction.mark_commit_unknown()
                    await asyncio.to_thread(transaction.finalize)
                    raise ApiError(
                        status.HTTP_500_INTERNAL_SERVER_ERROR,
                        "UPLOAD_INTEGRITY_UNKNOWN",
                        "database commit succeeded but file integrity is uncertain",
                    ) from integrity_error
                await asyncio.to_thread(transaction.finalize)
                return transaction.case
            if confirmation is None:
                transaction.mark_commit_unknown()
                await asyncio.to_thread(transaction.finalize)
                raise ApiError(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    "DATABASE_COMMIT_UNKNOWN",
                    "database commit result could not be confirmed",
                ) from exc
            await _safe_session_rollback(session)
            await asyncio.to_thread(transaction.rollback)
            if confirmation == COMMIT_CONFIRM_CONFLICT:
                raise ApiError(
                    status.HTTP_409_CONFLICT,
                    "DATABASE_COMMIT_CONFLICT",
                    "case id was committed with different content",
                ) from exc
            raise ApiError(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "DATABASE_COMMIT_FAILED",
                "case database commit failed",
            ) from exc
        await _safe_session_rollback(session)
        await asyncio.to_thread(transaction.rollback)
        raise
    try:
        transaction.verify_integrity(transaction.final_root)
    except UploadError as exc:
        transaction.mark_commit_unknown()
        await asyncio.to_thread(transaction.finalize)
        raise ApiError(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "UPLOAD_INTEGRITY_UNKNOWN",
            "case was committed but file integrity is uncertain",
        ) from exc
    await asyncio.to_thread(transaction.finalize)
    return transaction.case


async def _confirm_case_persisted(request: Request, expected_case: Case) -> str | None:
    try:
        async with request.app.state.database.session_factory() as confirmation:
            stored_case = await get_case(confirmation, expected_case.case_id)
    except (OSError, RuntimeError, SQLAlchemyError):
        return None
    if stored_case is None:
        return COMMIT_CONFIRM_MISSING
    if stored_case.model_dump(mode="json") == expected_case.model_dump(mode="json"):
        return COMMIT_CONFIRM_MATCH
    return COMMIT_CONFIRM_CONFLICT


async def _safe_session_rollback(session: AsyncSession) -> None:
    try:
        await session.rollback()
    except (OSError, RuntimeError, SQLAlchemyError):
        return


@router.get("/{case_id}", response_model=Case)
async def get_case_endpoint(
    case_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Case:
    case = await get_case(session, case_id)
    if case is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "CASE_NOT_FOUND",
            f"case {case_id} was not found",
        )
    return case


@router.post("/{case_id}/analyze", response_model=Run)
async def analyze_case_endpoint(
    case_id: str,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> Run:
    case = await get_case(session, case_id)
    if case is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND,
            "CASE_NOT_FOUND",
            f"case {case_id} was not found",
        )

    now = datetime.now(timezone.utc)
    runner = None
    if request.app.state.settings.runtime_profile == "local_fixture":
        run, evidence_list, report = build_fixture_analysis(case, now=now)
    else:
        runner = request.app.state.real_analysis_runner
        try:
            run, evidence_list, report = await asyncio.to_thread(
                runner.analyze,
                case,
                now=now,
            )
        except RealAnalysisError as exc:
            raise ApiError(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                exc.code,
                exc.message,
            ) from exc
    commit_started = False
    try:
        await save_analysis(session, run, evidence_list, report)
        commit_started = True
        await session.commit()
    except AnalysisConflictError as exc:
        await _safe_session_rollback(session)
        if runner is not None:
            runner.rollback_artifacts(evidence_list)
        raise ApiError(
            status.HTTP_409_CONFLICT,
            "ANALYSIS_CONFLICT",
            "analysis identifiers conflict",
        ) from exc
    except Exception as exc:
        LOGGER.exception("analysis persistence failed for run %s", run.run_id)
        await _safe_session_rollback(session)
        confirmation = (
            await _confirm_analysis_persisted(request, run, evidence_list, report)
            if commit_started
            else COMMIT_CONFIRM_MISSING
        )
        if confirmation == COMMIT_CONFIRM_MATCH:
            if runner is not None:
                runner.finalize_artifacts(evidence_list)
            return run
        if runner is not None:
            try:
                if confirmation == COMMIT_CONFIRM_MISSING:
                    # The runner only removes directories owned by this request.
                    runner.rollback_artifacts(evidence_list)
                else:
                    # Unknown/partial/conflicting commit: retain files and release
                    # the in-memory rollback registration, never delete blindly.
                    runner.finalize_artifacts(evidence_list)
            except Exception:
                LOGGER.exception("artifact settlement failed for run %s", run.run_id)
        code = (
            "ANALYSIS_PERSISTENCE_FAILED"
            if confirmation == COMMIT_CONFIRM_MISSING
            else "ANALYSIS_COMMIT_UNKNOWN"
        )
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            code,
            f"analysis persistence was not confirmed for run {run.run_id}",
        ) from exc
    if runner is not None:
        runner.finalize_artifacts(evidence_list)
    return run


async def _confirm_analysis_persisted(
    request: Request,
    run: Run,
    evidence_list: tuple[Evidence, ...],
    report: Report,
) -> str | None:
    """Read a fresh transaction; a missing Run alone does not permit cleanup."""
    try:
        async with request.app.state.database.session_factory() as confirmation:
            stored_run = await get_run(confirmation, run.run_id)
            stored_report = await get_report_for_run(confirmation, run.run_id)
            stored_evidence = await get_evidence_for_run(confirmation, run.run_id)
    except (OSError, RuntimeError, SQLAlchemyError, ValueError):
        LOGGER.exception("analysis commit confirmation failed for run %s", run.run_id)
        return None
    if stored_run is None and stored_report is None and not stored_evidence:
        return COMMIT_CONFIRM_MISSING
    if (
        stored_run == run
        and stored_report == report
        and sorted(stored_evidence, key=lambda item: item.evidence_id)
        == sorted(evidence_list, key=lambda item: item.evidence_id)
    ):
        return COMMIT_CONFIRM_MATCH
    return COMMIT_CONFIRM_CONFLICT
