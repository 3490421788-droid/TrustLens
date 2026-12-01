from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from src.schemas.evidence import Evidence


def test_valid_evidence_round_trips(valid_evidence_data: dict[str, Any]) -> None:
    evidence = Evidence.model_validate(valid_evidence_data)

    assert Evidence.model_validate_json(evidence.model_dump_json()) == evidence


@pytest.mark.parametrize(
    ("field", "value"),
    [("risk_score", 1.01), ("calibrated_score", -0.01)],
)
def test_evidence_rejects_bounded_score_outside_unit_interval(
    valid_evidence_data: dict[str, Any], field: str, value: float
) -> None:
    valid_evidence_data["score"][field] = value

    with pytest.raises(ValidationError):
        Evidence.model_validate(valid_evidence_data)


def test_evidence_allows_unbounded_finite_raw_score(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["score"]["raw_score"] = -3.2

    assert Evidence.model_validate(valid_evidence_data).score.raw_score == -3.2


@pytest.mark.parametrize("validation_mode", ["python", "json"])
def test_evidence_rejects_boolean_risk_score(
    valid_evidence_data: dict[str, Any], validation_mode: str
) -> None:
    valid_evidence_data["score"]["risk_score"] = True

    with pytest.raises(ValidationError):
        if validation_mode == "python":
            Evidence.model_validate(valid_evidence_data)
        else:
            Evidence.model_validate_json(json.dumps(valid_evidence_data))


def test_text_evidence_requires_span(valid_evidence_data: dict[str, Any]) -> None:
    valid_evidence_data["localization"].update(
        {
            "target_type": "text",
            "target_id": "post.content",
            "coordinate_space": None,
            "mask_artifact_id": None,
            "text_span": None,
        }
    )

    with pytest.raises(ValidationError, match="text_span"):
        Evidence.model_validate(valid_evidence_data)


def test_comment_evidence_requires_comment_ids(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["localization"].update(
        {
            "target_type": "comment",
            "target_id": "comment_cluster",
            "coordinate_space": None,
            "mask_artifact_id": None,
            "comment_ids": [],
        }
    )

    with pytest.raises(ValidationError, match="comment_ids"):
        Evidence.model_validate(valid_evidence_data)


def test_image_evidence_requires_coordinate_space(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["localization"]["coordinate_space"] = None

    with pytest.raises(ValidationError, match="coordinate_space"):
        Evidence.model_validate(valid_evidence_data)


def test_evidence_rejects_duplicate_claim_ids(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["relation"]["claim_ids"] = ["claim_01", "claim_01"]

    with pytest.raises(ValidationError, match="claim_ids"):
        Evidence.model_validate(valid_evidence_data)


def test_evidence_rejects_duplicate_source_refs(
    valid_evidence_data: dict[str, Any],
) -> None:
    source_ref = {
        "target_type": "image",
        "target_id": "img_01",
        "sha256": "a" * 64,
    }
    valid_evidence_data["provenance"]["source_refs"] = [source_ref, source_ref]

    with pytest.raises(ValidationError, match="source_refs"):
        Evidence.model_validate(valid_evidence_data)


def test_evidence_round_trips_structured_source_refs(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["provenance"]["source_refs"] = [
        {
            "target_type": "image",
            "target_id": "img_01",
            "sha256": "a" * 64,
        },
        {
            "target_type": "image",
            "target_id": "img_02",
            "sha256": "b" * 64,
        },
    ]

    evidence = Evidence.model_validate(valid_evidence_data)
    round_tripped = Evidence.model_validate_json(evidence.model_dump_json())

    assert round_tripped == evidence
    assert [ref.target_id for ref in evidence.provenance.source_refs] == [
        "img_01",
        "img_02",
    ]


def test_evidence_rejects_unknown_nested_field(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["producer"]["temperature"] = 0.0

    with pytest.raises(ValidationError):
        Evidence.model_validate(valid_evidence_data)
