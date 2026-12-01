"""完整案例的数据集清单记录。"""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import Field, model_validator

from .common import (
    DatasetSplit,
    NonEmptyStr,
    NonNegativeInt,
    ReadOnlyStringMapping,
    SafeRelativePath,
    SchemaVersion,
    Sha256,
    StrictModel,
    ensure_unique,
)


class LabeledTextSpan(StrictModel):
    start: NonNegativeInt
    end: NonNegativeInt
    label: NonEmptyStr

    @model_validator(mode="after")
    def validate_span_order(self) -> Self:
        if self.end <= self.start:
            raise ValueError("text span end must be greater than start")
        return self


class DatasetManifest(StrictModel):
    schema_version: SchemaVersion
    sample_id: NonEmptyStr
    case_path: SafeRelativePath
    source_type: NonEmptyStr
    source_url_or_generation_source: NonEmptyStr
    license_or_permission: NonEmptyStr
    original_asset_sha256: Annotated[tuple[Sha256, ...], Field(min_length=1)]
    content_type: Annotated[tuple[NonEmptyStr, ...], Field(min_length=1)]
    ground_truth_label: NonEmptyStr
    forgery_type: tuple[NonEmptyStr, ...]
    forgery_steps: tuple[NonEmptyStr, ...]
    text_spans: tuple[LabeledTextSpan, ...]
    image_mask_paths: tuple[SafeRelativePath, ...]
    comment_cluster_labels: ReadOnlyStringMapping
    generator_or_editor: NonEmptyStr
    group_id: NonEmptyStr
    split: DatasetSplit
    data_version: NonEmptyStr

    @model_validator(mode="after")
    def validate_manifest_consistency(self) -> Self:
        ensure_unique(self.original_asset_sha256, "original_asset_sha256")
        ensure_unique(self.content_type, "content_type")
        ensure_unique(self.forgery_type, "forgery_type")
        ensure_unique(self.forgery_steps, "forgery_steps")
        ensure_unique(self.image_mask_paths, "image_mask_paths")
        span_keys = [(span.start, span.end, span.label) for span in self.text_spans]
        ensure_unique(span_keys, "text_spans")

        if self.ground_truth_label == "normal" and (
            self.forgery_type or self.forgery_steps
        ):
            raise ValueError("normal sample cannot contain forgery details")
        if self.ground_truth_label == "manipulated" and (
            not self.forgery_type or not self.forgery_steps
        ):
            raise ValueError("manipulated sample requires forgery details")
        return self
