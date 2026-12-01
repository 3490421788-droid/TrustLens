from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from src.schemas.case import Case
from src.source_quarantine import QUARANTINED_IMAGE_SHA256


@pytest.mark.parametrize("image_hash", sorted(QUARANTINED_IMAGE_SHA256))
def test_known_quarantined_image_rejected_despite_claimed_source(
    valid_case_data: dict[str, Any], image_hash: str
) -> None:
    valid_case_data["source_type"] = "team_owned"
    valid_case_data["post"]["images"][0]["path"] = "renamed.jpg"
    valid_case_data["post"]["images"][0]["sha256"] = image_hash
    with pytest.raises(ValidationError, match="SOURCE_QUARANTINED"):
        Case.model_validate(valid_case_data)


def test_valid_case_round_trips(valid_case_data: dict[str, Any]) -> None:
    case = Case.model_validate(valid_case_data)

    assert Case.model_validate_json(case.model_dump_json()) == case


def test_case_requires_at_least_one_image(valid_case_data: dict[str, Any]) -> None:
    valid_case_data["post"]["images"] = []

    with pytest.raises(ValidationError):
        Case.model_validate(valid_case_data)


def test_case_allows_at_most_six_images(valid_case_data: dict[str, Any]) -> None:
    image = valid_case_data["post"]["images"][0]
    valid_case_data["post"]["images"] = [
        {**deepcopy(image), "image_id": f"img_{index}"} for index in range(7)
    ]

    with pytest.raises(ValidationError):
        Case.model_validate(valid_case_data)


def test_case_rejects_duplicate_image_ids(valid_case_data: dict[str, Any]) -> None:
    valid_case_data["post"]["images"][1]["image_id"] = "img_01"

    with pytest.raises(ValidationError, match="image_id"):
        Case.model_validate(valid_case_data)


def test_case_rejects_duplicate_comment_ids(valid_case_data: dict[str, Any]) -> None:
    valid_case_data["comments"].append(deepcopy(valid_case_data["comments"][0]))

    with pytest.raises(ValidationError, match="comment_id"):
        Case.model_validate(valid_case_data)


def test_case_requires_image_sha256(valid_case_data: dict[str, Any]) -> None:
    del valid_case_data["post"]["images"][0]["sha256"]

    with pytest.raises(ValidationError):
        Case.model_validate(valid_case_data)


def test_case_rejects_unsafe_image_path(valid_case_data: dict[str, Any]) -> None:
    valid_case_data["post"]["images"][0]["path"] = "../secret.jpg"

    with pytest.raises(ValidationError):
        Case.model_validate(valid_case_data)


@pytest.mark.parametrize(
    "unsafe_case_id",
    [r"..\..", "../..", ".", "..", "case.", "case..", "/absolute", r"C:\absolute"],
)
def test_case_rejects_unsafe_case_id(
    valid_case_data: dict[str, Any], unsafe_case_id: str
) -> None:
    valid_case_data["case_id"] = unsafe_case_id

    with pytest.raises(ValidationError, match="case_id"):
        Case.model_validate(valid_case_data)


def test_case_rejects_naive_comment_timestamp(
    valid_case_data: dict[str, Any],
) -> None:
    valid_case_data["comments"][0]["timestamp"] = "2026-07-01T10:03:00"

    with pytest.raises(ValidationError):
        Case.model_validate(valid_case_data)


@pytest.mark.parametrize("validation_mode", ["python", "json"])
def test_case_rejects_numeric_string_rating(
    valid_case_data: dict[str, Any], validation_mode: str
) -> None:
    valid_case_data["comments"][0]["rating"] = "5"

    with pytest.raises(ValidationError):
        if validation_mode == "python":
            Case.model_validate(valid_case_data)
        else:
            Case.model_validate_json(json.dumps(valid_case_data))


@pytest.mark.parametrize("validation_mode", ["python", "json"])
def test_case_rejects_unix_numeric_timestamp(
    valid_case_data: dict[str, Any], validation_mode: str
) -> None:
    valid_case_data["comments"][0]["timestamp"] = 1_786_000_000

    with pytest.raises(ValidationError):
        if validation_mode == "python":
            Case.model_validate(valid_case_data)
        else:
            Case.model_validate_json(json.dumps(valid_case_data))


def test_case_rejects_invalid_account_hash(valid_case_data: dict[str, Any]) -> None:
    valid_case_data["comments"][0]["account_id_hash"] = "sha256:abc"

    with pytest.raises(ValidationError):
        Case.model_validate(valid_case_data)


def test_case_rejects_unknown_field(valid_case_data: dict[str, Any]) -> None:
    valid_case_data["unexpected"] = True

    with pytest.raises(ValidationError):
        Case.model_validate(valid_case_data)
