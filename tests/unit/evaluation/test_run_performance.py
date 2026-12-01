from __future__ import annotations

from copy import deepcopy

import pytest

from src.evaluation import build_run_performance_report
from src.schemas import Run


def _valid_run_data() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "run_id": "run_base",
        "case_id": "case_perf",
        "status": "analyzing",
        "runtime_profile": "local_fallback",
        "created_at": "2026-08-04T12:00:00+08:00",
        "started_at": "2026-08-04T12:00:01+08:00",
        "finished_at": None,
        "duration_ms": None,
        "modules": [
            {
                "module_name": "image_manipulation",
                "status": "completed",
                "started_at": "2026-08-04T12:00:10+08:00",
                "finished_at": "2026-08-04T12:00:22+08:00",
                "duration_ms": 12000,
                "retry_count": 0,
                "timeout_ms": 60000,
                "model_profile": "standard_v1",
                "failure_code": None,
                "fallback_used": False,
                "is_precomputed": False,
                "output_evidence_ids": ["EV_IMG_003"],
            }
        ],
        "report_id": None,
        "failure_code": None,
    }


def _completed_run(
    valid_run_data: dict[str, object],
    index: int,
    *,
    duration_ms: int = 1000,
    runtime_profile: str = "local_fallback",
) -> Run:
    payload = deepcopy(valid_run_data)
    payload.update(
        {
            "run_id": f"run_perf_{index:03d}",
            "status": "completed",
            "runtime_profile": runtime_profile,
            "finished_at": "2026-08-04T12:00:30+08:00",
            "duration_ms": duration_ms,
            "report_id": f"report_perf_{index:03d}",
        }
    )
    return Run.model_validate(payload)


def test_report_unlocks_only_after_twenty_comparable_runs() -> None:
    valid_run_data = _valid_run_data()
    records = [
        (
            f"run-{index}.json",
            _completed_run(valid_run_data, index, duration_ms=1000 + index),
        )
        for index in range(20)
    ]

    report = build_run_performance_report(records)

    assert report["status"] == "ready"
    assert report["formal_performance_claim_allowed"] is True
    group = report["configurations"][0]
    assert group["sample_gate"]["status"] == "passed"
    assert group["duration"]["count"] == 20
    assert group["failure_rate"] == 0.0


def test_report_keeps_small_samples_descriptive() -> None:
    valid_run_data = _valid_run_data()
    records = [("single.json", _completed_run(valid_run_data, 1))]

    report = build_run_performance_report(records)

    assert report["status"] == "insufficient_runs"
    assert report["formal_performance_claim_allowed"] is False
    group = report["configurations"][0]
    assert group["sample_gate"]["formal_performance_claim_allowed"] is False
    assert "20 comparable runs" in group["sample_gate"]["reasons"][0]
    assert report["measurement_scope"]["peak_vram_mib"] is None


def test_report_separates_different_model_configurations() -> None:
    valid_run_data = _valid_run_data()
    first = _completed_run(valid_run_data, 1)
    changed_payload = first.model_dump(mode="json")
    changed_payload["run_id"] = "run_perf_changed"
    changed_payload["modules"][0]["model_profile"] = "different-model-lock"
    changed = Run.model_validate(changed_payload)

    report = build_run_performance_report(
        [("first.json", first), ("changed.json", changed)]
    )

    assert report["configuration_count"] == 2
    assert {group["observation_count"] for group in report["configurations"]} == {1}


def test_report_counts_partial_failure_and_fallback() -> None:
    valid_run_data = _valid_run_data()
    completed = _completed_run(valid_run_data, 1)
    partial_payload = completed.model_dump(mode="json")
    partial_payload["run_id"] = "run_perf_partial"
    partial_payload["status"] = "partial_failed"
    partial_payload["modules"][0]["status"] = "fallback_completed"
    partial_payload["modules"][0]["fallback_used"] = True
    partial = Run.model_validate(partial_payload)

    report = build_run_performance_report(
        [("completed.json", completed), ("partial.json", partial)], minimum_runs=2
    )
    group = report["configurations"][0]

    assert group["failure_count"] == 1
    assert group["failure_rate"] == 0.5
    assert group["fallback_run_count"] == 1
    assert group["fallback_run_rate"] == 0.5
    assert group["modules"][0]["fallback_rate"] == 0.5


def test_report_rejects_duplicate_run_ids() -> None:
    valid_run_data = _valid_run_data()
    run = _completed_run(valid_run_data, 1)
    with pytest.raises(ValueError, match="run_id values must be unique"):
        build_run_performance_report([("one", run), ("two", run)])
