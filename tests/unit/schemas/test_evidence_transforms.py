from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from src.schemas.evidence import TransformStep

TRANSFORM_ADAPTER = TypeAdapter(TransformStep)


@pytest.mark.parametrize(
    "payload",
    [
        {"operation": "exif_transpose", "orientation": 6},
        {
            "operation": "color_convert",
            "source_mode": "RGBA",
            "target_mode": "RGB",
        },
        {
            "operation": "resize",
            "size": {"width": 512, "height": 512},
            "interpolation": "bilinear",
            "keep_aspect_ratio": False,
            "antialias": True,
        },
        {
            "operation": "pad",
            "padding": {"top": 1, "right": 2, "bottom": 3, "left": 4},
            "mode": "constant",
            "fill": [0.0, 0.0, 0.0],
        },
        {
            "operation": "crop",
            "box": {"left": 0, "top": 1, "right": 100, "bottom": 101},
        },
        {
            "operation": "normalize",
            "mean": [0.485, 0.456, 0.406],
            "std": [0.229, 0.224, 0.225],
            "input_range": {"min": 0.0, "max": 1.0},
        },
        {
            "operation": "align",
            "method": "similarity",
            "source_target_id": "img_01",
            "reference_target_id": "img_02",
            "matrix": [1.0, 0.0, 2.0, 0.0, 1.0, 3.0],
            "output_size": {"width": 640, "height": 480},
            "interpolation": "bilinear",
            "border_mode": "reflect",
            "border_fill": None,
        },
        {
            "operation": "align",
            "method": "perspective",
            "source_target_id": "img_01",
            "reference_target_id": "img_02",
            "matrix": [1.0, 0.0, 2.0, 0.0, 1.0, 3.0, 0.0, 0.0, 1.0],
            "output_size": {"width": 640, "height": 480},
            "interpolation": "bicubic",
            "border_mode": "constant",
            "border_fill": [0.0, 0.0, 0.0],
        },
    ],
)
def test_core_transform_accepts_valid_payload(payload: dict[str, Any]) -> None:
    step = TRANSFORM_ADAPTER.validate_python(payload)

    assert step.operation == payload["operation"]


@pytest.mark.parametrize(
    "payload",
    [
        {"operation": "exif_transpose", "orientation": 0},
        {"operation": "exif_transpose", "orientation": 9},
        {
            "operation": "color_convert",
            "source_mode": "RGB",
            "target_mode": "RGB",
        },
        {
            "operation": "resize",
            "size": {"width": 0, "height": 512},
            "interpolation": "bilinear",
            "keep_aspect_ratio": False,
            "antialias": True,
        },
        {
            "operation": "resize",
            "size": {"width": 512, "height": 512},
            "interpolation": "linear",
            "keep_aspect_ratio": False,
            "antialias": True,
        },
        {
            "operation": "pad",
            "padding": {"top": 0, "right": 0, "bottom": 0, "left": 0},
            "mode": "constant",
            "fill": [0.0],
        },
        {
            "operation": "pad",
            "padding": {"top": 1, "right": 0, "bottom": 0, "left": 0},
            "mode": "constant",
            "fill": None,
        },
        {
            "operation": "pad",
            "padding": {"top": 1, "right": 0, "bottom": 0, "left": 0},
            "mode": "reflect",
            "fill": [0.0],
        },
        {
            "operation": "crop",
            "box": {"left": 10, "top": 0, "right": 10, "bottom": 100},
        },
        {
            "operation": "normalize",
            "mean": [0.5, 0.5],
            "std": [0.5],
            "input_range": {"min": 0.0, "max": 1.0},
        },
        {
            "operation": "normalize",
            "mean": [0.5],
            "std": [0.0],
            "input_range": {"min": 0.0, "max": 1.0},
        },
        {
            "operation": "normalize",
            "mean": [0.5],
            "std": [0.5],
            "input_range": {"min": 1.0, "max": 1.0},
        },
        {
            "operation": "align",
            "method": "similarity",
            "source_target_id": "img_01",
            "reference_target_id": "img_01",
            "matrix": [1.0, 0.0, 2.0, 0.0, 1.0, 3.0],
            "output_size": {"width": 640, "height": 480},
            "interpolation": "bilinear",
            "border_mode": "reflect",
            "border_fill": None,
        },
        {
            "operation": "align",
            "method": "perspective",
            "source_target_id": "img_01",
            "reference_target_id": "img_02",
            "matrix": [1.0, 0.0, 2.0, 0.0, 1.0, 3.0],
            "output_size": {"width": 640, "height": 480},
            "interpolation": "bilinear",
            "border_mode": "reflect",
            "border_fill": None,
        },
        {
            "operation": "align",
            "method": "affine",
            "source_target_id": "img_01",
            "reference_target_id": "img_02",
            "matrix": [1.0, 0.0, float("nan"), 0.0, 1.0, 3.0],
            "output_size": {"width": 640, "height": 480},
            "interpolation": "bilinear",
            "border_mode": "reflect",
            "border_fill": None,
        },
    ],
)
def test_core_transform_rejects_invalid_payload(payload: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TRANSFORM_ADAPTER.validate_python(payload)


def test_transform_rejects_unknown_operation() -> None:
    with pytest.raises(ValidationError):
        TRANSFORM_ADAPTER.validate_python({"operation": "decode_rgb"})


def test_transform_rejects_boolean_numeric_field() -> None:
    with pytest.raises(ValidationError):
        TRANSFORM_ADAPTER.validate_python(
            {
                "operation": "resize",
                "size": {"width": True, "height": 512},
                "interpolation": "bilinear",
                "keep_aspect_ratio": False,
                "antialias": True,
            }
        )


def test_custom_transform_freezes_nested_json() -> None:
    step = TRANSFORM_ADAPTER.validate_python(
        {
            "operation": "custom",
            "name": "jpeg_roundtrip",
            "parameters": {
                "quality": 90,
                "flags": [True, None],
                "nested": {"mode": "baseline"},
            },
        }
    )

    with pytest.raises(TypeError):
        step.parameters["quality"] = 80
    with pytest.raises(TypeError):
        step.parameters["nested"]["mode"] = "progressive"
    assert step.parameters["flags"] == (True, None)
    assert json.loads(step.model_dump_json())["parameters"] == {
        "quality": 90,
        "flags": [True, None],
        "nested": {"mode": "baseline"},
    }


@pytest.mark.parametrize(
    "parameters",
    [
        {"value": float("nan")},
        {"value": float("inf")},
        {"value": {"set"}},
        {"value": b"bytes"},
        {"value": object()},
        {"": "empty key"},
    ],
)
def test_custom_transform_rejects_non_json_parameters(
    parameters: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        TRANSFORM_ADAPTER.validate_python(
            {
                "operation": "custom",
                "name": "invalid_parameters",
                "parameters": parameters,
            }
        )


@pytest.mark.parametrize(
    "name",
    [
        "exif_transpose",
        "color_convert",
        "resize",
        "pad",
        "crop",
        "normalize",
        "align",
    ],
)
def test_custom_transform_cannot_shadow_core_operation(name: str) -> None:
    with pytest.raises(ValidationError):
        TRANSFORM_ADAPTER.validate_python(
            {"operation": "custom", "name": name, "parameters": {}}
        )
