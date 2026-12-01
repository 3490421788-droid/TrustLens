"""共享 Pydantic 合同对象的数据库快照读写。"""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.schemas import (
    Case,
    Evidence,
    Report,
    Run,
    validate_evidence_context,
    validate_report_references,
    validate_run_evidence_references,
)

from .models import CaseRow, EvidenceRow, ReportRow, RunRow


class CaseAlreadyExistsError(ValueError):
    pass


class AnalysisConflictError(ValueError):
    pass


def _validate_analysis_identity(run: Run, report: Report) -> None:
    mismatches = [
        name
        for name, matches in (
            ("report.report_id != run.report_id", report.report_id == run.report_id),
            ("report.run_id != run.run_id", report.run_id == run.run_id),
            ("report.case_id != run.case_id", report.case_id == run.case_id),
        )
        if not matches
    ]
    if mismatches:
        raise AnalysisConflictError(
            f"analysis identifiers conflict: {', '.join(mismatches)}"
        )


async def create_case(session: AsyncSession, case: Case) -> None:
    if await session.get(CaseRow, case.case_id) is not None:
        raise CaseAlreadyExistsError(f"case {case.case_id} already exists")

    session.add(
        CaseRow(
            case_id=case.case_id,
            source_type=case.source_type,
            payload_json=case.model_dump_json(),
            created_at=case.metadata.ingested_at,
        )
    )
    try:
        await session.flush()
    except IntegrityError as exc:
        raise CaseAlreadyExistsError(f"case {case.case_id} already exists") from exc


async def get_case(session: AsyncSession, case_id: str) -> Case | None:
    row = await session.get(CaseRow, case_id)
    if row is None:
        return None
    return Case.model_validate_json(row.payload_json)


async def save_analysis(
    session: AsyncSession,
    run: Run,
    evidence_list: Sequence[Evidence],
    report: Report,
) -> None:
    _validate_analysis_identity(run, report)

    case = await get_case(session, run.case_id)
    if case is None:
        raise AnalysisConflictError(f"case {run.case_id} does not exist")

    validate_evidence_context(case, run, evidence_list)
    validate_run_evidence_references(run, evidence_list)
    validate_report_references(report, evidence_list)

    updated_at = run.finished_at or run.created_at
    run_row = RunRow(
        run_id=run.run_id,
        case_id=run.case_id,
        status=run.status.value,
        runtime_profile=run.runtime_profile.value,
        payload_json=run.model_dump_json(),
        created_at=run.created_at,
        updated_at=updated_at,
    )
    try:
        session.add(run_row)
        await session.flush()
        session.add_all(
            [
                EvidenceRow(
                    evidence_id=evidence.evidence_id,
                    case_id=evidence.case_id,
                    run_id=evidence.run_id,
                    payload_json=evidence.model_dump_json(),
                    created_at=evidence.created_at,
                )
                for evidence in evidence_list
            ]
        )
        session.add(
            ReportRow(
                report_id=report.report_id,
                case_id=report.case_id,
                run_id=report.run_id,
                payload_json=report.model_dump_json(),
                created_at=updated_at,
            )
        )
        await session.flush()
    except IntegrityError as exc:
        raise AnalysisConflictError("analysis identifiers conflict") from exc


async def get_run(session: AsyncSession, run_id: str) -> Run | None:
    row = await session.get(RunRow, run_id)
    if row is None:
        return None
    return Run.model_validate_json(row.payload_json)


async def get_evidence_for_run(
    session: AsyncSession,
    run_id: str,
) -> tuple[Evidence, ...]:
    result = await session.scalars(
        select(EvidenceRow)
        .where(EvidenceRow.run_id == run_id)
        .order_by(EvidenceRow.evidence_id)
    )
    return tuple(Evidence.model_validate_json(row.payload_json) for row in result.all())


async def get_report_for_run(
    session: AsyncSession,
    run_id: str,
) -> Report | None:
    row = await session.scalar(select(ReportRow).where(ReportRow.run_id == run_id))
    if row is None:
        return None
    return Report.model_validate_json(row.payload_json)
