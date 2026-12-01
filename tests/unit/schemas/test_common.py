from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import TypeAdapter, ValidationError

from src.schemas.common import (
    AlignmentMethod,
    ArtifactKind,
    FiniteFloat,
    Interpolation,
    PaddingMode,
    SafeRelativePath,
    Sha256,
    TimezoneAwareDatetime,
    UnitScore,
)


def test_evidence_1_1_enum_values_are_frozen() -> None:
    assert {item.value for item in ArtifactKind} == {
        "mask",
        "heatmap",
        "alignment",
        "raw_output",
        "visualization",
    }
    assert {item.value for item in Interpolation} == {
        "nearest",
        "bilinear",
        "bicubic",
        "area",
        "lanczos",
    }
    assert {item.value for item in PaddingMode} == {
        "constant",
        "reflect",
        "replicate",
    }
    assert {item.value for item in AlignmentMethod} == {
        "similarity",
        "affine",
        "perspective",
    }


def test_accepts_safe_posix_relative_path() -> None:
    adapter = TypeAdapter(SafeRelativePath)

    assert adapter.validate_python("post/image.jpg") == "post/image.jpg"


@pytest.mark.parametrize(
    "value",
    ["../secret.txt", "C:/secret.txt", "/etc/passwd", r"\\server\share\a.jpg"],
)
def test_rejects_unsafe_path(value: str) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(SafeRelativePath).validate_python(value)


def test_rejects_naive_datetime() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(TimezoneAwareDatetime).validate_python(
            datetime(2026, 8, 5, 12, 0, tzinfo=timezone.utc).replace(tzinfo=None)
        )


@pytest.mark.parametrize("numeric_type", [UnitScore, FiniteFloat])
def test_numeric_contract_types_reject_booleans(numeric_type: object) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(numeric_type).validate_python(True)


@pytest.mark.parametrize("numeric_type", [UnitScore, FiniteFloat])
def test_numeric_contract_types_reject_numeric_strings(numeric_type: object) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(numeric_type).validate_python("0.5")


def test_rejects_unix_numeric_timestamp() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(TimezoneAwareDatetime).validate_python(1_786_000_000)


def test_rejects_non_sha256_digest() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(Sha256).validate_python("abc")
