from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from src.schemas.run import Run


def test_valid_analyzing_run_round_trips(valid_run_data: dict[str, Any]) -> None:
    run = Run.model_validate(valid_run_data)

    assert Run.model_validate_json(run.model_dump_json()) == run


@pytest.mark.parametrize("status", ["completed", "partial_failed"])
def test_valid_report_producing_terminal_run(
    valid_run_data: dict[str, Any], status: str
) -> None:
    valid_run_data.update(
        {
            "status": status,
            "finished_at": "2026-08-04T12:00:30+08:00",
            "duration_ms": 29000,
            "report_id": "report_001",
        }
    )

    assert Run.model_validate(valid_run_data).status == status


def test_valid_failed_terminal_run(valid_run_data: dict[str, Any]) -> None:
    valid_run_data.update(
        {
            "status": "failed",
            "finished_at": "2026-08-04T12:00:30+08:00",
            "duration_ms": 29000,
            "failure_code": "INPUT_VALIDATION_FAILED",
        }
    )

    assert Run.model_validate(valid_run_data).failure_code == "INPUT_VALIDATION_FAILED"


def test_failed_run_allows_missing_started_at(
    valid_run_data: dict[str, Any],
) -> None:
    valid_run_data.update(
        {
            "status": "failed",
            "started_at": None,
            "finished_at": "2026-08-04T12:00:00+08:00",
            "duration_ms": 0,
            "failure_code": "INPUT_VALIDATION_FAILED",
        }
    )

    run = Run.model_validate(valid_run_data)

    assert run.started_at is None


@pytest.mark.parametrize(
    ("field", "value"),
    [("status", "paused"), ("runtime_profile", "developer_machine")],
)
def test_run_rejects_unknown_closed_value(
    valid_run_data: dict[str, Any], field: str, value: str
) -> None:
    valid_run_data[field] = value

    with pytest.raises(ValidationError):
        Run.model_validate(valid_run_data)


def test_nonterminal_run_rejects_finish_fields(valid_run_data: dict[str, Any]) -> None:
    valid_run_data.update(
        {"finished_at": "2026-08-04T12:00:30+08:00", "duration_ms": 29000}
    )

    with pytest.raises(ValidationError, match="nonterminal"):
        Run.model_validate(valid_run_data)


def test_completed_run_requires_report(valid_run_data: dict[str, Any]) -> None:
    valid_run_data.update(
        {
            "status": "completed",
            "finished_at": "2026-08-04T12:00:30+08:00",
            "duration_ms": 29000,
            "report_id": None,
        }
    )

    with pytest.raises(ValidationError, match="report_id"):
        Run.model_validate(valid_run_data)


def test_failed_run_requires_failure_code(valid_run_data: dict[str, Any]) -> None:
    valid_run_data.update(
        {
            "status": "failed",
            "finished_at": "2026-08-04T12:00:30+08:00",
            "duration_ms": 29000,
        }
    )

    with pytest.raises(ValidationError, match="failure_code"):
        Run.model_validate(valid_run_data)


def test_run_rejects_duplicate_module_names(valid_run_data: dict[str, Any]) -> None:
    valid_run_data["modules"].append(deepcopy(valid_run_data["modules"][0]))

    with pytest.raises(ValidationError, match="module_name"):
        Run.model_validate(valid_run_data)


def test_running_module_requires_start_time(valid_run_data: dict[str, Any]) -> None:
    valid_run_data["modules"][0].update(
        {
            "status": "running",
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "output_evidence_ids": [],
        }
    )

    with pytest.raises(ValidationError, match="running"):
        Run.model_validate(valid_run_data)


def test_running_module_rejects_finish_time(valid_run_data: dict[str, Any]) -> None:
    valid_run_data["modules"][0].update(
        {"status": "running", "duration_ms": None, "output_evidence_ids": []}
    )

    with pytest.raises(ValidationError, match="running"):
        Run.model_validate(valid_run_data)


@pytest.mark.parametrize("status", ["failed", "timed_out"])
def test_failed_module_requires_failure_code(
    valid_run_data: dict[str, Any], status: str
) -> None:
    valid_run_data["modules"][0].update(
        {"status": status, "failure_code": None, "output_evidence_ids": []}
    )

    with pytest.raises(ValidationError, match="failure_code"):
        Run.model_validate(valid_run_data)


@pytest.mark.parametrize("status", ["failed", "timed_out"])
def test_failed_module_allows_missing_timing_facts(
    valid_run_data: dict[str, Any], status: str
) -> None:
    valid_run_data["modules"][0].update(
        {
            "status": status,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "failure_code": "MODEL_LOAD_FAILED",
            "output_evidence_ids": [],
        }
    )

    module = Run.model_validate(valid_run_data).modules[0]

    assert module.failure_code == "MODEL_LOAD_FAILED"


def test_failed_assignment_leaves_module_snapshot_unchanged(
    valid_run_data: dict[str, Any],
) -> None:
    module = Run.model_validate(valid_run_data).modules[0]

    with pytest.raises(ValidationError):
        module.status = "running"

    assert module.status == "completed"


def test_completed_module_requires_duration(valid_run_data: dict[str, Any]) -> None:
    valid_run_data["modules"][0]["duration_ms"] = None

    with pytest.raises(ValidationError, match="completed"):
        Run.model_validate(valid_run_data)


def test_module_rejects_duplicate_output_evidence(
    valid_run_data: dict[str, Any],
) -> None:
    valid_run_data["modules"][0]["output_evidence_ids"] = [
        "EV_IMG_003",
        "EV_IMG_003",
    ]

    with pytest.raises(ValidationError, match="output_evidence_ids"):
        Run.model_validate(valid_run_data)


@pytest.mark.parametrize("field", ["duration_ms", "retry_count", "timeout_ms"])
def test_module_rejects_negative_counters(
    valid_run_data: dict[str, Any], field: str
) -> None:
    valid_run_data["modules"][0][field] = -1

    with pytest.raises(ValidationError):
        Run.model_validate(valid_run_data)
