from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from src.schemas.dataset_manifest import DatasetManifest


def test_valid_manifest_round_trips(valid_manifest_data: dict[str, Any]) -> None:
    manifest = DatasetManifest.model_validate(valid_manifest_data)

    assert DatasetManifest.model_validate_json(manifest.model_dump_json()) == manifest


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("case_path", "../case.json"),
        ("image_mask_paths", ["C:/mask.png"]),
    ],
)
def test_manifest_rejects_unsafe_paths(
    valid_manifest_data: dict[str, Any], field: str, value: object
) -> None:
    valid_manifest_data[field] = value

    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(valid_manifest_data)


def test_manifest_rejects_invalid_asset_hash(
    valid_manifest_data: dict[str, Any],
) -> None:
    valid_manifest_data["original_asset_sha256"] = ["invalid"]

    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(valid_manifest_data)


def test_manifest_requires_original_asset_hash(
    valid_manifest_data: dict[str, Any],
) -> None:
    valid_manifest_data["original_asset_sha256"] = []

    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(valid_manifest_data)


@pytest.mark.parametrize(
    "field",
    ["original_asset_sha256", "content_type", "forgery_type", "image_mask_paths"],
)
def test_manifest_rejects_duplicate_list_values(
    valid_manifest_data: dict[str, Any], field: str
) -> None:
    valid_manifest_data[field].append(valid_manifest_data[field][0])

    with pytest.raises(ValidationError, match=field):
        DatasetManifest.model_validate(valid_manifest_data)


def test_manifest_rejects_invalid_span(valid_manifest_data: dict[str, Any]) -> None:
    valid_manifest_data["text_spans"] = [{"start": 6, "end": 4, "label": "time_claim"}]

    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(valid_manifest_data)


def test_manifest_rejects_unsupported_split(
    valid_manifest_data: dict[str, Any],
) -> None:
    valid_manifest_data["split"] = "development"

    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(valid_manifest_data)


@pytest.mark.parametrize("field", ["group_id", "data_version"])
def test_manifest_rejects_empty_identity_field(
    valid_manifest_data: dict[str, Any], field: str
) -> None:
    valid_manifest_data[field] = "   "

    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(valid_manifest_data)


def test_normal_manifest_rejects_forgery_details(
    valid_manifest_data: dict[str, Any],
) -> None:
    valid_manifest_data["ground_truth_label"] = "normal"

    with pytest.raises(ValidationError, match="normal"):
        DatasetManifest.model_validate(valid_manifest_data)


def test_manipulated_manifest_requires_forgery_details(
    valid_manifest_data: dict[str, Any],
) -> None:
    valid_manifest_data["forgery_type"] = []
    valid_manifest_data["forgery_steps"] = []

    with pytest.raises(ValidationError, match="manipulated"):
        DatasetManifest.model_validate(valid_manifest_data)


def test_manifest_rejects_unknown_field(valid_manifest_data: dict[str, Any]) -> None:
    valid_manifest_data["unexpected"] = True

    with pytest.raises(ValidationError):
        DatasetManifest.model_validate(valid_manifest_data)


def test_manifest_comment_labels_are_immutable(
    valid_manifest_data: dict[str, Any],
) -> None:
    manifest = DatasetManifest.model_validate(valid_manifest_data)

    with pytest.raises(TypeError):
        manifest.comment_cluster_labels["c002"] = "template_cluster_02"
