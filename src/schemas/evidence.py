"""模型与规则模块输出的可追溯 Evidence。"""

from __future__ import annotations

import math
from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, Literal, Self

from pydantic import (
    Field,
    StrictBool,
    field_serializer,
    field_validator,
    model_validator,
)

from .common import (
    AlignmentMethod,
    ArtifactKind,
    EvidenceStrength,
    FiniteFloat,
    InputQuality,
    Interpolation,
    NonEmptyStr,
    NonNegativeInt,
    PaddingMode,
    PositiveInt,
    RelationStatus,
    SafeRelativePath,
    Sha256,
    StrictModel,
    TargetType,
    TimezoneAwareDatetime,
    UnitScore,
    ensure_unique,
)


class Producer(StrictModel):
    method: NonEmptyStr
    model_name: NonEmptyStr
    model_revision: NonEmptyStr
    role: NonEmptyStr
    preprocess_version: NonEmptyStr


class EvidenceScore(StrictModel):
    raw_score: FiniteFloat
    calibrated_score: UnitScore | None
    risk_score: UnitScore
    evidence_strength: EvidenceStrength
    input_quality: InputQuality
    threshold_version: NonEmptyStr


class SourceReference(StrictModel):
    target_type: TargetType
    target_id: NonEmptyStr
    sha256: Sha256


class Artifact(StrictModel):
    artifact_id: NonEmptyStr
    kind: ArtifactKind
    path: SafeRelativePath
    sha256: Sha256
    media_type: NonEmptyStr


class Provenance(StrictModel):
    input_sha256: Sha256
    artifacts: tuple[Artifact, ...]
    source_refs: tuple[SourceReference, ...]

    @model_validator(mode="after")
    def validate_unique_references(self) -> Self:
        ensure_unique(
            [artifact.artifact_id for artifact in self.artifacts],
            "artifact_id",
        )
        ensure_unique(
            [artifact.path for artifact in self.artifacts],
            "artifact path",
        )
        ensure_unique(
            [(ref.target_type, ref.target_id) for ref in self.source_refs],
            "source_refs",
        )
        return self


class TextSpan(StrictModel):
    start: NonNegativeInt
    end: NonNegativeInt

    @model_validator(mode="after")
    def validate_span_order(self) -> Self:
        if self.end <= self.start:
            raise ValueError("text_span.end must be greater than text_span.start")
        return self


class ImageSize(StrictModel):
    width: PositiveInt
    height: PositiveInt


class Padding(StrictModel):
    top: NonNegativeInt
    right: NonNegativeInt
    bottom: NonNegativeInt
    left: NonNegativeInt

    @model_validator(mode="after")
    def validate_nonzero_padding(self) -> Self:
        if not any((self.top, self.right, self.bottom, self.left)):
            raise ValueError("padding must change at least one edge")
        return self


class CropBox(StrictModel):
    left: NonNegativeInt
    top: NonNegativeInt
    right: PositiveInt
    bottom: PositiveInt

    @model_validator(mode="after")
    def validate_box_order(self) -> Self:
        if self.right <= self.left or self.bottom <= self.top:
            raise ValueError("crop box must use ordered half-open boundaries")
        return self


class NumericRange(StrictModel):
    min: FiniteFloat
    max: FiniteFloat

    @model_validator(mode="after")
    def validate_range_order(self) -> Self:
        if self.max <= self.min:
            raise ValueError("numeric range max must be greater than min")
        return self


class ExifTransposeStep(StrictModel):
    operation: Literal["exif_transpose"]
    orientation: Annotated[int, Field(strict=True, ge=1, le=8)]


class ColorConvertStep(StrictModel):
    operation: Literal["color_convert"]
    source_mode: NonEmptyStr
    target_mode: NonEmptyStr

    @model_validator(mode="after")
    def validate_mode_change(self) -> Self:
        if self.source_mode == self.target_mode:
            raise ValueError("color conversion modes must be different")
        return self


class ResizeStep(StrictModel):
    operation: Literal["resize"]
    size: ImageSize
    interpolation: Interpolation
    keep_aspect_ratio: StrictBool
    antialias: StrictBool | None


class PadStep(StrictModel):
    operation: Literal["pad"]
    padding: Padding
    mode: PaddingMode
    fill: Annotated[tuple[FiniteFloat, ...], Field(min_length=1)] | None

    @model_validator(mode="after")
    def validate_fill_for_mode(self) -> Self:
        if self.mode is PaddingMode.CONSTANT and self.fill is None:
            raise ValueError("constant padding requires fill")
        if self.mode is not PaddingMode.CONSTANT and self.fill is not None:
            raise ValueError("non-constant padding cannot define fill")
        return self


class CropStep(StrictModel):
    operation: Literal["crop"]
    box: CropBox


class NormalizeStep(StrictModel):
    operation: Literal["normalize"]
    mean: Annotated[tuple[FiniteFloat, ...], Field(min_length=1)]
    std: Annotated[tuple[FiniteFloat, ...], Field(min_length=1)]
    input_range: NumericRange

    @model_validator(mode="after")
    def validate_channels(self) -> Self:
        if len(self.mean) != len(self.std):
            raise ValueError("normalize mean and std must have equal lengths")
        if any(value <= 0.0 for value in self.std):
            raise ValueError("normalize std values must be greater than zero")
        return self


class AlignStep(StrictModel):
    operation: Literal["align"]
    method: AlignmentMethod
    source_target_id: NonEmptyStr
    reference_target_id: NonEmptyStr
    matrix: Annotated[tuple[FiniteFloat, ...], Field(min_length=1)]
    output_size: ImageSize
    interpolation: Interpolation
    border_mode: PaddingMode
    border_fill: Annotated[tuple[FiniteFloat, ...], Field(min_length=1)] | None

    @model_validator(mode="after")
    def validate_alignment(self) -> Self:
        if self.source_target_id == self.reference_target_id:
            raise ValueError("alignment source and reference must be different")
        expected = 9 if self.method is AlignmentMethod.PERSPECTIVE else 6
        if len(self.matrix) != expected:
            raise ValueError(
                f"{self.method.value} alignment requires {expected} matrix values"
            )
        if self.border_mode is PaddingMode.CONSTANT and self.border_fill is None:
            raise ValueError("constant alignment border requires border_fill")
        if (
            self.border_mode is not PaddingMode.CONSTANT
            and self.border_fill is not None
        ):
            raise ValueError("non-constant alignment border cannot define border_fill")
        return self


CORE_TRANSFORM_OPERATIONS = frozenset(
    {
        "exif_transpose",
        "color_convert",
        "resize",
        "pad",
        "crop",
        "normalize",
        "align",
    }
)


def _validate_json_value(value: object) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("custom parameters must contain finite JSON numbers")
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError("custom parameter keys must be non-empty strings")
            _validate_json_value(item)
        return
    if isinstance(value, list):
        for item in value:
            _validate_json_value(item)
        return
    raise ValueError("custom parameters must contain JSON-compatible values")


def _freeze_json_value(value: object) -> object:
    if isinstance(value, dict):
        return MappingProxyType(
            {key: _freeze_json_value(item) for key, item in value.items()}
        )
    if isinstance(value, list):
        return tuple(_freeze_json_value(item) for item in value)
    return value


def _thaw_json_value(value: object) -> object:
    if isinstance(value, Mapping):
        return {key: _thaw_json_value(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_thaw_json_value(item) for item in value]
    return value


class CustomStep(StrictModel):
    operation: Literal["custom"]
    name: NonEmptyStr
    parameters: Mapping[str, object]

    @field_validator("name")
    @classmethod
    def validate_custom_name(cls, value: str) -> str:
        if value in CORE_TRANSFORM_OPERATIONS:
            raise ValueError("custom name cannot shadow a core transform operation")
        return value

    @field_validator("parameters", mode="before")
    @classmethod
    def validate_json_parameters(cls, value: object) -> object:
        if not isinstance(value, dict):
            raise TypeError("custom parameters must be a JSON object")
        _validate_json_value(value)
        return value

    @field_validator("parameters")
    @classmethod
    def freeze_json_parameters(
        cls, value: Mapping[str, object]
    ) -> Mapping[str, object]:
        return _freeze_json_value(dict(value))  # type: ignore[return-value]

    @field_serializer("parameters")
    def serialize_json_parameters(
        self, value: Mapping[str, object]
    ) -> dict[str, object]:
        return _thaw_json_value(value)  # type: ignore[return-value]


TransformStep = Annotated[
    ExifTransposeStep
    | ColorConvertStep
    | ResizeStep
    | PadStep
    | CropStep
    | NormalizeStep
    | AlignStep
    | CustomStep,
    Field(discriminator="operation"),
]


class Localization(StrictModel):
    target_type: TargetType
    target_id: NonEmptyStr
    coordinate_space: NonEmptyStr | None
    mask_artifact_id: NonEmptyStr | None
    text_span: TextSpan | None
    comment_ids: tuple[NonEmptyStr, ...]
    transform_chain: tuple[TransformStep, ...]

    @model_validator(mode="after")
    def validate_target_fields(self) -> Self:
        ensure_unique(self.comment_ids, "comment_ids")
        if self.target_type is TargetType.IMAGE:
            if self.coordinate_space is None:
                raise ValueError("image localization requires coordinate_space")
            if self.text_span is not None or self.comment_ids:
                raise ValueError(
                    "image localization cannot contain text/comment targets"
                )
        elif self.target_type is TargetType.TEXT:
            if self.text_span is None:
                raise ValueError("text localization requires text_span")
            if self.mask_artifact_id is not None or self.comment_ids:
                raise ValueError(
                    "text localization cannot contain image artifact/comment targets"
                )
        elif self.target_type is TargetType.COMMENT:
            if not self.comment_ids:
                raise ValueError("comment localization requires comment_ids")
            if self.mask_artifact_id is not None or self.text_span is not None:
                raise ValueError(
                    "comment localization cannot contain image artifact/text targets"
                )
        return self


class EvidenceRelation(StrictModel):
    status: RelationStatus
    claim_ids: tuple[NonEmptyStr, ...]

    @model_validator(mode="after")
    def validate_unique_claim_ids(self) -> Self:
        ensure_unique(self.claim_ids, "claim_ids")
        return self


class Evidence(StrictModel):
    schema_version: Literal["1.1"]
    evidence_id: NonEmptyStr
    case_id: NonEmptyStr
    run_id: NonEmptyStr
    dimension: NonEmptyStr
    finding: NonEmptyStr
    producer: Producer
    score: EvidenceScore
    provenance: Provenance
    localization: Localization
    relation: EvidenceRelation
    limitations: tuple[NonEmptyStr, ...]
    created_at: TimezoneAwareDatetime

    @model_validator(mode="after")
    def validate_evidence_consistency(self) -> Self:
        ensure_unique(self.limitations, "limitations")
        mask_artifact_id = self.localization.mask_artifact_id
        if mask_artifact_id is not None:
            artifacts_by_id = {
                artifact.artifact_id: artifact for artifact in self.provenance.artifacts
            }
            mask = artifacts_by_id.get(mask_artifact_id)
            if mask is None:
                raise ValueError("mask_artifact_id must reference an existing artifact")
            if mask.kind is not ArtifactKind.MASK:
                raise ValueError(
                    "mask_artifact_id must reference an artifact with kind=mask"
                )
        return self
