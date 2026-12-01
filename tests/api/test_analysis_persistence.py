"""CPU fault injection: real SQLite snapshots, synthetic runner, owned files."""

from datetime import datetime
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from services.api.app import create_app
from services.api.config import ApiSettings
from services.api.real_analysis import RealAnalysisRunner
from services.api.repositories import get_evidence_for_run, get_report_for_run, get_run
from services.api.routes import cases
from src.schemas import Case
from tests.api.test_real_analysis import FakeRealRunner


class OwnedArtifactRunner(FakeRealRunner):
    def __init__(self, root: Path) -> None:
        super().__init__()
        self.owner = RealAnalysisRunner(ApiSettings(artifact_root=root))
        self.root = root

    def analyze(self, case: Case, *, now: datetime):
        result = super().analyze(case, now=now)
        self.run, evidence, _ = result
        self.owned = self.root / "artifacts" / case.case_id / evidence[0].evidence_id
        self.shared = self.root / "artifacts" / case.case_id / evidence[1].evidence_id
        self.owned.mkdir(parents=True)
        self.shared.mkdir(parents=True)
        (self.owned / "new.txt").write_text("new request artifact", encoding="utf-8")
        (self.shared / "keep.txt").write_text(
            "existing shared artifact", encoding="utf-8"
        )
        self.owner._register_pending_rollback(evidence, (self.owned,))
        return result

    def rollback_artifacts(self, evidence_list):
        super().rollback_artifacts(evidence_list)
        self.owner.rollback_artifacts(evidence_list)

    def finalize_artifacts(self, evidence_list):
        super().finalize_artifacts(evidence_list)
        self.owner.finalize_artifacts(evidence_list)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault,expected_status,persisted,keep_owned",
    [
        ("none", 200, True, True),
        ("save", 503, False, False),
        ("commit", 503, False, False),
        ("ack", 200, True, True),
        ("confirmation_unavailable", 503, False, True),
        ("confirmation_mismatch", 503, True, True),
    ],
)
async def test_analysis_persistence_faults(
    tmp_path,
    valid_case,
    monkeypatch,
    caplog,
    fault,
    expected_status,
    persisted,
    keep_owned,
):
    runner = OwnedArtifactRunner(tmp_path / "runtime")
    app = create_app(
        ApiSettings(
            database_url=f"sqlite+aiosqlite:///{(tmp_path / 'fault.db').as_posix()}",
            runtime_profile="local_fallback",
            replay_root=None,
        ),
        real_analysis_runner=runner,
    )
    original_error = OperationalError("injected persistence failure", {}, None)
    original_save = cases.save_analysis
    original_commit = AsyncSession.commit
    original_get_report = cases.get_report_for_run

    async def failed_save(*args):
        # All rows have actually been flushed before the injected error.
        await original_save(*args)
        raise original_error

    async def failed_commit(session):
        if fault in {"ack", "confirmation_mismatch"}:
            await original_commit(session)
        raise original_error

    async def failed_confirmation(*args):
        raise OperationalError("confirmation unavailable", {}, None)

    async def mismatched_confirmation(*args):
        report = await original_get_report(*args)
        return report.model_copy(update={"case_id": "different_case"})

    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        assert (
            await client.post("/api/cases", json=valid_case.model_dump(mode="json"))
        ).status_code == 201
        if fault == "save":
            monkeypatch.setattr(cases, "save_analysis", failed_save)
        elif fault != "none":
            monkeypatch.setattr(AsyncSession, "commit", failed_commit)
        if fault == "confirmation_unavailable":
            monkeypatch.setattr(cases, "get_run", failed_confirmation)
        elif fault == "confirmation_mismatch":
            monkeypatch.setattr(cases, "get_report_for_run", mismatched_confirmation)

        response = await client.post(f"/api/cases/{valid_case.case_id}/analyze")
        assert response.status_code == expected_status
        if expected_status == 200:
            assert response.json() == runner.run.model_dump(mode="json")
        else:
            expected_code = (
                "ANALYSIS_COMMIT_UNKNOWN"
                if keep_owned
                else "ANALYSIS_PERSISTENCE_FAILED"
            )
            assert response.json()["error"]["code"] == expected_code
            assert runner.run.run_id in response.json()["error"]["message"]
            assert "status" not in response.json()  # Never a fabricated completed Run.
        if fault != "none":
            assert any(
                r.exc_info and r.exc_info[1] is original_error for r in caplog.records
            )

        async with app.state.database.session_factory() as session:
            stored_run = await get_run(session, runner.run.run_id)
            stored_report = await get_report_for_run(session, runner.run.run_id)
            stored_evidence = await get_evidence_for_run(session, runner.run.run_id)
        assert (stored_run is not None) is persisted
        assert (stored_report is not None) is persisted
        assert bool(stored_evidence) is persisted
        assert (await client.get(f"/api/runs/{runner.run.run_id}")).status_code == (
            200 if persisted else 404
        )
        assert (
            await client.get(f"/api/runs/{runner.run.run_id}/report")
        ).status_code == (200 if persisted else 404)
        # Failures are not registered as frozen historical successes.
        assert (await client.get("/api/replays")).json()["items"] == []
        assert (
            await client.get(f"/api/replays/{runner.run.run_id}")
        ).status_code == 404

    assert runner.owned.exists() is keep_owned
    assert (runner.shared / "keep.txt").read_text(
        encoding="utf-8"
    ) == "existing shared artifact"
    assert not runner.owner._pending_rollbacks
    assert len(runner.calls) == 1
