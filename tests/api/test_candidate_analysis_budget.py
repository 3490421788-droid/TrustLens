"""Finite sequential demo sessions; no model loading or listening service."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Event

import pytest
from pydantic import ValidationError

from services.api.config import ApiSettings
from services.api.real_analysis import RealAnalysisError, RealAnalysisRunner


def test_candidate_budget_is_explicit_finite_environment_setting(monkeypatch):
    monkeypatch.delenv("TRUSTLENS_XMODAL_CANDIDATE_ANALYSIS_LIMIT", raising=False)
    assert ApiSettings().xmodal_candidate_analysis_limit == 1
    monkeypatch.setenv("TRUSTLENS_XMODAL_CANDIDATE_ANALYSIS_LIMIT", "5")
    assert ApiSettings().xmodal_candidate_analysis_limit == 5


@pytest.mark.parametrize("limit", [0, -1, 11])
def test_candidate_budget_rejects_unbounded_or_excessive_values(limit):
    with pytest.raises(ValidationError):
        ApiSettings(xmodal_candidate_analysis_limit=limit)


def test_candidate_failed_attempts_consume_configured_budget(
    tmp_path, monkeypatch, valid_case
):
    runner = RealAnalysisRunner(
        ApiSettings(
            xmodal_enabled=True,
            xmodal_candidate_manifest=tmp_path / "not-loaded.json",
            xmodal_candidate_analysis_limit=2,
        )
    )
    calls = []

    def fail(case, *, now):
        calls.append(case.case_id)
        raise RealAnalysisError("SYNTHETIC_FAILURE", "no model execution")

    monkeypatch.setattr(runner, "_analyze", fail)
    for _ in range(2):
        with pytest.raises(RealAnalysisError, match="SYNTHETIC_FAILURE"):
            runner.analyze(valid_case, now=datetime.now(timezone.utc))
    with pytest.raises(RealAnalysisError, match="CANDIDATE_REQUEST_BUDGET_EXHAUSTED"):
        runner.analyze(valid_case, now=datetime.now(timezone.utc))
    assert len(calls) == 2


def test_candidate_busy_rejection_does_not_consume_next_slot(
    tmp_path, monkeypatch, valid_case
):
    runner = RealAnalysisRunner(
        ApiSettings(
            xmodal_enabled=True,
            xmodal_candidate_manifest=tmp_path / "not-loaded.json",
            xmodal_candidate_analysis_limit=2,
        )
    )
    entered, release = Event(), Event()
    calls = []

    def hold(case, *, now):
        calls.append(case.case_id)
        entered.set()
        assert release.wait(timeout=5)
        raise RealAnalysisError("SYNTHETIC_FAILURE", "no model execution")

    monkeypatch.setattr(runner, "_analyze", hold)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(runner.analyze, valid_case, now=datetime.now(timezone.utc))
        try:
            assert entered.wait(timeout=5)
            with pytest.raises(
                RealAnalysisError, match="CANDIDATE_ANALYSIS_IN_PROGRESS"
            ):
                runner.analyze(valid_case, now=datetime.now(timezone.utc))
            assert len(calls) == 1
        finally:
            release.set()
        with pytest.raises(RealAnalysisError, match="SYNTHETIC_FAILURE"):
            first.result(timeout=5)
    with pytest.raises(RealAnalysisError, match="SYNTHETIC_FAILURE"):
        runner.analyze(valid_case, now=datetime.now(timezone.utc))
    with pytest.raises(RealAnalysisError, match="CANDIDATE_REQUEST_BUDGET_EXHAUSTED"):
        runner.analyze(valid_case, now=datetime.now(timezone.utc))
    assert len(calls) == 2


@pytest.mark.parametrize("enabled", [False, True])
def test_budget_does_not_limit_non_candidate_path(monkeypatch, valid_case, enabled):
    runner = RealAnalysisRunner(ApiSettings(xmodal_enabled=enabled))
    sentinel = object()
    monkeypatch.setattr(runner, "_analyze", lambda *a, **kw: sentinel)
    for _ in range(3):
        assert runner.analyze(valid_case, now=datetime.now(timezone.utc)) is sentinel
