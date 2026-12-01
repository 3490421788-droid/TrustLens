from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from services.api.database import Database
from services.api.fixture_analysis import build_fixture_analysis
from services.api.models import RunRow
from services.api.repositories import (
    AnalysisConflictError,
    create_case,
    get_evidence_for_run,
    get_report_for_run,
    get_run,
    save_analysis,
)
from services.api.routes import cases as case_routes
from src.schemas import (
    Case,
    Evidence,
    Report,
    Run,
    validate_evidence_context,
    validate_report_references,
    validate_run_evidence_references,
)

FIXED_TIME = datetime(2026, 8, 6, 12, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_analyze_case_then_read_run_report_and_evidence(
    client: AsyncClient,
    app: FastAPI,
    valid_case: Case,
) -> None:
    payload = valid_case.model_dump(mode="json")
    assert (await client.post("/api/cases", json=payload)).status_code == 201

    analyzed = await client.post(f"/api/cases/{valid_case.case_id}/analyze")
    assert analyzed.status_code == 200
    run = Run.model_validate(analyzed.json())
    assert run.status == "completed"

    run_response = await client.get(f"/api/runs/{run.run_id}")
    report_response = await client.get(f"/api/runs/{run.run_id}/report")
    assert run_response.status_code == 200
    assert Run.model_validate(run_response.json()) == run
    assert report_response.status_code == 200
    report = Report.model_validate(report_response.json())

    async with app.state.database.session_factory() as session:
        evidence_list = await get_evidence_for_run(session, run.run_id)

    validate_evidence_context(valid_case, run, evidence_list)
    validate_run_evidence_references(run, evidence_list)
    validate_report_references(report, evidence_list)


@pytest.mark.asyncio
async def test_missing_analysis_resources_return_stable_errors(
    client: AsyncClient,
) -> None:
    missing_case = await client.post("/api/cases/missing/analyze")
    missing_run = await client.get("/api/runs/missing")
    missing_report = await client.get("/api/runs/missing/report")

    assert missing_case.status_code == 404
    assert missing_case.json()["error"]["code"] == "CASE_NOT_FOUND"
    assert missing_run.status_code == 404
    assert missing_run.json()["error"]["code"] == "RUN_NOT_FOUND"
    assert missing_report.status_code == 404
    assert missing_report.json()["error"]["code"] == "RUN_NOT_FOUND"


@pytest.mark.asyncio
async def test_existing_run_without_report_returns_not_ready(
    client: AsyncClient,
    app: FastAPI,
    valid_case: Case,
) -> None:
    payload = valid_case.model_dump(mode="json")
    assert (await client.post("/api/cases", json=payload)).status_code == 201
    pending = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_pending",
            "case_id": valid_case.case_id,
            "status": "queued",
            "runtime_profile": "local_fixture",
            "created_at": FIXED_TIME,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )
    async with app.state.database.session_factory() as session:
        session.add(
            RunRow(
                run_id=pending.run_id,
                case_id=pending.case_id,
                status=pending.status,
                runtime_profile=pending.runtime_profile,
                payload_json=pending.model_dump_json(),
                created_at=pending.created_at,
                updated_at=pending.created_at,
            )
        )
        await session.commit()

    response = await client.get(f"/api/runs/{pending.run_id}/report")

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "REPORT_NOT_READY",
            "message": "report for run run_pending is not ready",
        }
    }


@pytest.mark.asyncio
async def test_analysis_conflict_rolls_back_all_new_snapshots(
    database: Database,
    valid_case: Case,
) -> None:
    async with database.session_factory() as session:
        await create_case(session, valid_case)
        await session.commit()

    first_run, first_evidence, first_report = build_fixture_analysis(
        valid_case,
        now=FIXED_TIME,
    )
    async with database.session_factory() as session:
        await save_analysis(session, first_run, first_evidence, first_report)
        await session.commit()

    second_run, second_evidence, second_report = build_fixture_analysis(
        valid_case,
        now=FIXED_TIME,
    )
    colliding_id = first_evidence[0].evidence_id
    evidence_payload = second_evidence[0].model_dump(mode="json")
    evidence_payload["evidence_id"] = colliding_id
    colliding_evidence = (Evidence.model_validate(evidence_payload),)
    run_payload = second_run.model_dump(mode="json")
    run_payload["modules"][0]["output_evidence_ids"] = [colliding_id]
    second_run = Run.model_validate(run_payload)
    report_payload = second_report.model_dump(mode="json")
    report_payload["supporting_evidence_ids"] = [colliding_id]
    report_payload["dimensions"][1]["evidence_ids"] = [colliding_id]
    second_report = Report.model_validate(report_payload)

    async with database.session_factory() as session:
        with pytest.raises(AnalysisConflictError):
            await save_analysis(
                session,
                second_run,
                colliding_evidence,
                second_report,
            )
        await session.rollback()

    async with database.session_factory() as session:
        assert await get_run(session, second_run.run_id) is None
        assert await get_report_for_run(session, second_run.run_id) is None
        assert await get_evidence_for_run(session, second_run.run_id) == ()
        assert await get_run(session, first_run.run_id) == first_run


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "mismatched_value", "message"),
    [
        ("report_id", "report_mismatched", "report.report_id != run.report_id"),
        ("run_id", "run_mismatched", "report.run_id != run.run_id"),
        ("case_id", "case_mismatched", "report.case_id != run.case_id"),
    ],
)
async def test_analysis_identity_mismatch_writes_nothing_and_can_retry(
    database: Database,
    valid_case: Case,
    field: str,
    mismatched_value: str,
    message: str,
) -> None:
    async with database.session_factory() as session:
        await create_case(session, valid_case)
        await session.commit()

    run, evidence_list, report = build_fixture_analysis(valid_case, now=FIXED_TIME)
    report_payload = report.model_dump(mode="json")
    report_payload[field] = mismatched_value
    mismatched_report = Report.model_validate(report_payload)

    async with database.session_factory() as session:
        with pytest.raises(AnalysisConflictError, match=message):
            await save_analysis(session, run, evidence_list, mismatched_report)
        await session.commit()

    async with database.session_factory() as session:
        assert await get_run(session, run.run_id) is None
        assert await get_evidence_for_run(session, run.run_id) == ()
        assert await get_report_for_run(session, run.run_id) is None

    async with database.session_factory() as session:
        await save_analysis(session, run, evidence_list, report)
        await session.commit()

    async with database.session_factory() as session:
        assert await get_run(session, run.run_id) == run
        assert await get_evidence_for_run(session, run.run_id) == evidence_list
        assert await get_report_for_run(session, run.run_id) == report


@pytest.mark.asyncio
async def test_analysis_identity_conflict_maps_to_stable_api_error(
    client: AsyncClient,
    app: FastAPI,
    valid_case: Case,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = valid_case.model_dump(mode="json")
    assert (await client.post("/api/cases", json=payload)).status_code == 201
    original_build = case_routes.build_fixture_analysis
    captured_run: Run | None = None

    def build_mismatched_analysis(
        case: Case,
        *,
        now: datetime,
    ) -> tuple[Run, tuple[Evidence, ...], Report]:
        nonlocal captured_run
        run, evidence_list, report = original_build(case, now=now)
        captured_run = run
        report_payload = report.model_dump(mode="json")
        report_payload["run_id"] = "run_mismatched"
        return run, evidence_list, Report.model_validate(report_payload)

    monkeypatch.setattr(
        case_routes, "build_fixture_analysis", build_mismatched_analysis
    )

    response = await client.post(f"/api/cases/{valid_case.case_id}/analyze")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ANALYSIS_CONFLICT"
    assert captured_run is not None
    async with app.state.database.session_factory() as session:
        assert await get_run(session, captured_run.run_id) is None
        assert await get_evidence_for_run(session, captured_run.run_id) == ()
        assert await get_report_for_run(session, captured_run.run_id) is None
