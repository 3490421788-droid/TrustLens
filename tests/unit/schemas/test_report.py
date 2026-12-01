from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from src.schemas.report import Report


def test_valid_report_round_trips(valid_report_data: dict[str, Any]) -> None:
    report = Report.model_validate(valid_report_data)

    assert Report.model_validate_json(report.model_dump_json()) == report


def test_report_requires_all_four_dimensions(
    valid_report_data: dict[str, Any],
) -> None:
    valid_report_data["dimensions"].pop()

    with pytest.raises(ValidationError, match="dimensions"):
        Report.model_validate(valid_report_data)


def test_report_rejects_duplicate_dimension(
    valid_report_data: dict[str, Any],
) -> None:
    valid_report_data["dimensions"][3] = deepcopy(valid_report_data["dimensions"][0])

    with pytest.raises(ValidationError, match="dimensions"):
        Report.model_validate(valid_report_data)


def test_completed_dimension_requires_evidence(
    valid_report_data: dict[str, Any],
) -> None:
    valid_report_data["dimensions"][1]["evidence_ids"] = []

    with pytest.raises(ValidationError, match="completed"):
        Report.model_validate(valid_report_data)


def test_completed_dimension_requires_risk_score(
    valid_report_data: dict[str, Any],
) -> None:
    valid_report_data["dimensions"][1]["risk_score"] = None

    with pytest.raises(ValidationError, match="completed"):
        Report.model_validate(valid_report_data)


@pytest.mark.parametrize(
    ("field", "value"),
    [("risk_score", 0.2), ("evidence_ids", ["EV_TEXT_001"])],
)
def test_unavailable_dimension_rejects_results(
    valid_report_data: dict[str, Any], field: str, value: object
) -> None:
    valid_report_data["dimensions"][0][field] = value

    with pytest.raises(ValidationError, match="unavailable"):
        Report.model_validate(valid_report_data)


def test_dimension_rejects_duplicate_evidence_ids(
    valid_report_data: dict[str, Any],
) -> None:
    valid_report_data["dimensions"][1]["evidence_ids"] = [
        "EV_IMG_003",
        "EV_IMG_003",
    ]

    with pytest.raises(ValidationError, match="evidence_ids"):
        Report.model_validate(valid_report_data)


def test_report_rejects_overlapping_support_and_conflict(
    valid_report_data: dict[str, Any],
) -> None:
    valid_report_data["conflicting_evidence_ids"] = ["EV_IMG_003"]

    with pytest.raises(ValidationError, match="supporting.*conflicting"):
        Report.model_validate(valid_report_data)


def test_report_rejects_negative_duration(valid_report_data: dict[str, Any]) -> None:
    valid_report_data["duration_ms"] = -1

    with pytest.raises(ValidationError):
        Report.model_validate(valid_report_data)


def test_report_rejects_unknown_field(valid_report_data: dict[str, Any]) -> None:
    valid_report_data["overall"]["probability"] = 0.62

    with pytest.raises(ValidationError):
        Report.model_validate(valid_report_data)


def test_failed_assignment_leaves_dimension_snapshot_unchanged(
    valid_report_data: dict[str, Any],
) -> None:
    report = Report.model_validate(valid_report_data)
    dimension = next(
        item for item in report.dimensions if item.dimension == "image_forensics"
    )

    with pytest.raises(ValidationError):
        dimension.status = "unavailable"

    assert dimension.status == "completed"


def test_report_dimension_collection_is_immutable(
    valid_report_data: dict[str, Any],
) -> None:
    report = Report.model_validate(valid_report_data)

    with pytest.raises(AttributeError):
        report.dimensions.pop()
