from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from src.schemas.evidence import Evidence


def test_evidence_1_1_round_trips_multiple_artifacts(
    valid_evidence_data: dict[str, Any],
) -> None:
    evidence = Evidence.model_validate(valid_evidence_data)
    restored = Evidence.model_validate_json(evidence.model_dump_json())

    assert restored == evidence
    assert [item.artifact_id for item in evidence.provenance.artifacts] == [
        "art_mask",
        "art_raw_output",
    ]
    with pytest.raises(TypeError):
        evidence.provenance.artifacts[0] = evidence.provenance.artifacts[1]


def test_evidence_rejects_version_1_0(valid_evidence_data: dict[str, Any]) -> None:
    valid_evidence_data["schema_version"] = "1.0"

    with pytest.raises(ValidationError):
        Evidence.model_validate(valid_evidence_data)


@pytest.mark.parametrize(
    ("field", "replacement"),
    [
        ("artifact_id", "art_mask"),
        ("path", "artifacts/EV_IMG_003/mask.png"),
    ],
)
def test_evidence_rejects_duplicate_artifact_identity(
    valid_evidence_data: dict[str, Any], field: str, replacement: str
) -> None:
    duplicate = deepcopy(valid_evidence_data["provenance"]["artifacts"][1])
    duplicate[field] = replacement
    if field == "path":
        duplicate["artifact_id"] = "art_duplicate_path"
    valid_evidence_data["provenance"]["artifacts"].append(duplicate)

    with pytest.raises(ValidationError, match=field):
        Evidence.model_validate(valid_evidence_data)


@pytest.mark.parametrize("path", ["../mask.png", "C:/mask.png", "/mask.png"])
def test_evidence_rejects_unsafe_artifact_path(
    valid_evidence_data: dict[str, Any], path: str
) -> None:
    valid_evidence_data["provenance"]["artifacts"][0]["path"] = path

    with pytest.raises(ValidationError):
        Evidence.model_validate(valid_evidence_data)


@pytest.mark.parametrize(
    ("field", "value"),
    [("kind", "other"), ("sha256", "invalid")],
)
def test_evidence_rejects_invalid_artifact_field(
    valid_evidence_data: dict[str, Any], field: str, value: str
) -> None:
    valid_evidence_data["provenance"]["artifacts"][0][field] = value

    with pytest.raises(ValidationError):
        Evidence.model_validate(valid_evidence_data)


def test_evidence_rejects_missing_mask_artifact(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["localization"]["mask_artifact_id"] = "art_missing"

    with pytest.raises(ValidationError, match="existing artifact"):
        Evidence.model_validate(valid_evidence_data)


def test_evidence_rejects_non_mask_localization_reference(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["localization"]["mask_artifact_id"] = "art_raw_output"

    with pytest.raises(ValidationError, match="kind=mask"):
        Evidence.model_validate(valid_evidence_data)


@pytest.mark.parametrize("target_type", ["text", "comment"])
def test_non_image_evidence_rejects_mask_reference(
    valid_evidence_data: dict[str, Any], target_type: str
) -> None:
    localization = valid_evidence_data["localization"]
    localization["target_type"] = target_type
    localization["coordinate_space"] = None
    if target_type == "text":
        localization["target_id"] = "post.content"
        localization["text_span"] = {"start": 0, "end": 2}
    else:
        localization["target_id"] = "comment_cluster"
        localization["comment_ids"] = ["c001"]

    with pytest.raises(ValidationError, match="image"):
        Evidence.model_validate(valid_evidence_data)


def test_rule_evidence_allows_empty_artifacts(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["provenance"]["artifacts"] = []
    valid_evidence_data["localization"]["mask_artifact_id"] = None

    evidence = Evidence.model_validate(valid_evidence_data)

    assert evidence.provenance.artifacts == ()


@pytest.mark.parametrize("legacy_field", ["artifact_sha256", "mask_path"])
def test_evidence_rejects_legacy_fields(
    valid_evidence_data: dict[str, Any], legacy_field: str
) -> None:
    if legacy_field == "artifact_sha256":
        valid_evidence_data["provenance"][legacy_field] = "f" * 64
    else:
        valid_evidence_data["localization"][legacy_field] = "legacy/mask.png"

    with pytest.raises(ValidationError):
        Evidence.model_validate(valid_evidence_data)


def test_evidence_rejects_legacy_transform_scale(
    valid_evidence_data: dict[str, Any],
) -> None:
    valid_evidence_data["localization"]["transform_chain"] = [
        {"operation": "resize", "scale": 0.5}
    ]

    with pytest.raises(ValidationError):
        Evidence.model_validate(valid_evidence_data)
