"""Formal evaluation labels kept separate from the five runtime contracts."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, StrictBool, model_validator

from .case import Case
from .common import (
    NonEmptyStr,
    NonNegativeInt,
    SafeRelativePath,
    Sha256,
    StrictModel,
    TimezoneAwareDatetime,
    ensure_unique,
)
from .dataset_manifest import DatasetManifest


class GroundTruthSpan(StrictModel):
    start: NonNegativeInt
    end: NonNegativeInt

    @model_validator(mode="after")
    def validate_order(self) -> Self:
        if self.end <= self.start:
            raise ValueError("span.end must be greater than span.start")
        return self


class AnnotationReview(StrictModel):
    status: Literal["draft", "reviewed", "approved", "rejected"]
    created_by_role: NonEmptyStr
    reviewed_by_roles: tuple[NonEmptyStr, ...]
    approved_at: TimezoneAwareDatetime | None

    @model_validator(mode="after")
    def validate_independent_review(self) -> Self:
        ensure_unique(self.reviewed_by_roles, "reviewed_by_roles")
        if self.created_by_role in self.reviewed_by_roles:
            raise ValueError("creator cannot independently review the same annotation")
        if (
            self.status in {"reviewed", "approved", "rejected"}
            and not self.reviewed_by_roles
        ):
            raise ValueError("reviewed annotation requires an independent reviewer")
        if self.status == "approved" and self.approved_at is None:
            raise ValueError("approved annotation requires approved_at")
        if self.status != "approved" and self.approved_at is not None:
            raise ValueError("approved_at is only valid for approved annotations")
        return self


class MaskGroundTruth(StrictModel):
    target_image_id: NonEmptyStr
    mask_path: SafeRelativePath
    mask_sha256: Sha256
    annotation_type: Literal["weak_polygon_v1", "pixel_gold_v1"]
    suitable_for: tuple[
        Literal[
            "qualitative_localization",
            "adapter_smoke",
            "pixel_iou",
            "pixel_f1",
            "training_gold_mask",
        ],
        ...,
    ]
    limitations: tuple[NonEmptyStr, ...]

    @model_validator(mode="after")
    def validate_metric_suitability(self) -> Self:
        ensure_unique(self.suitable_for, "suitable_for")
        ensure_unique(self.limitations, "mask limitations")
        pixel_metrics = {"pixel_iou", "pixel_f1", "training_gold_mask"}
        if self.annotation_type == "weak_polygon_v1" and pixel_metrics.intersection(
            self.suitable_for
        ):
            raise ValueError("weak polygon cannot be used as a pixel gold mask")
        if self.annotation_type == "pixel_gold_v1" and not {
            "pixel_iou",
            "pixel_f1",
        }.issubset(self.suitable_for):
            raise ValueError("pixel gold mask must support pixel_iou and pixel_f1")
        return self


class ClaimGroundTruth(StrictModel):
    claim_id: NonEmptyStr
    target_id: Literal["post.content"]
    span: GroundTruthSpan
    verdict: Literal["supported", "contradicted", "not_verifiable"]
    evidence_source_ids: tuple[NonEmptyStr, ...]
    rationale: NonEmptyStr

    @model_validator(mode="after")
    def validate_sources(self) -> Self:
        ensure_unique(self.evidence_source_ids, "claim evidence_source_ids")
        if self.verdict != "not_verifiable" and not self.evidence_source_ids:
            raise ValueError("supported/contradicted claim requires evidence sources")
        return self


class CommentClusterGroundTruth(StrictModel):
    cluster_id: NonEmptyStr
    comment_ids: Annotated[tuple[NonEmptyStr, ...], Field(min_length=1)]
    verdict: Literal["coordinated", "organic", "indeterminate"]
    has_account_behavior_features: StrictBool
    label_basis: tuple[NonEmptyStr, ...]

    @model_validator(mode="after")
    def validate_behavior_basis(self) -> Self:
        ensure_unique(self.comment_ids, "comment_ids")
        ensure_unique(self.label_basis, "comment label_basis")
        if self.verdict != "indeterminate" and (
            not self.has_account_behavior_features or not self.label_basis
        ):
            raise ValueError(
                "coordinated/organic label requires account behavior features and basis"
            )
        return self


class EvaluationGroundTruth(StrictModel):
    schema_version: Literal["1.0"]
    sample_id: NonEmptyStr
    dataset_version: NonEmptyStr
    source_domain: Literal["synthetic", "real", "mixed"]
    case_label: Literal["normal", "manipulated", "indeterminate"]
    case_label_quality: Literal["gold", "weak"]
    review: AnnotationReview
    masks: tuple[MaskGroundTruth, ...]
    claims: tuple[ClaimGroundTruth, ...]
    comment_clusters: tuple[CommentClusterGroundTruth, ...]
    limitations: tuple[NonEmptyStr, ...]

    @model_validator(mode="after")
    def validate_complete_annotation(self) -> Self:
        ensure_unique(
            [item.target_image_id for item in self.masks], "mask target_image_id"
        )
        ensure_unique([item.mask_path for item in self.masks], "mask_path")
        ensure_unique([item.claim_id for item in self.claims], "claim_id")
        ensure_unique([item.cluster_id for item in self.comment_clusters], "cluster_id")
        ensure_unique(self.limitations, "ground truth limitations")
        if self.case_label == "indeterminate" and self.case_label_quality == "gold":
            raise ValueError("indeterminate case label cannot be gold")
        if any(mask.annotation_type == "pixel_gold_v1" for mask in self.masks) and (
            self.review.status != "approved"
        ):
            raise ValueError("pixel gold masks require approved independent review")
        return self


def validate_evaluation_ground_truth_context(
    ground_truth: EvaluationGroundTruth,
    manifest: DatasetManifest,
    case: Case,
) -> None:
    """Validate label targets against the immutable dataset and Case contracts."""

    if (
        ground_truth.sample_id != manifest.sample_id
        or case.case_id != manifest.sample_id
    ):
        raise ValueError("ground truth, manifest, and Case sample IDs must match")
    if ground_truth.dataset_version != manifest.data_version:
        raise ValueError(
            "ground truth dataset_version must match manifest data_version"
        )
    if (
        ground_truth.case_label != "indeterminate"
        and ground_truth.case_label != manifest.ground_truth_label
    ):
        raise ValueError("ground truth case_label must match manifest label")
    if (
        ground_truth.source_domain == "synthetic"
        and "synthetic" not in manifest.source_type
    ):
        raise ValueError("synthetic source_domain does not match manifest source_type")
    if ground_truth.source_domain == "real" and "synthetic" in manifest.source_type:
        raise ValueError("real source_domain does not match manifest source_type")

    image_ids = {image.image_id for image in case.post.images}
    manifest_masks = set(manifest.image_mask_paths)
    for mask in ground_truth.masks:
        if mask.target_image_id not in image_ids:
            raise ValueError(f"mask references missing image {mask.target_image_id}")
        if mask.mask_path not in manifest_masks:
            raise ValueError(f"mask path is absent from manifest: {mask.mask_path}")
    for claim in ground_truth.claims:
        if claim.span.end > len(case.post.content):
            raise ValueError(f"claim span exceeds post.content: {claim.claim_id}")

    available_comments = {comment.comment_id for comment in case.comments}
    labeled_comments: list[str] = []
    for cluster in ground_truth.comment_clusters:
        missing = set(cluster.comment_ids) - available_comments
        if missing:
            raise ValueError(
                f"comment cluster references missing comments: {sorted(missing)}"
            )
        labeled_comments.extend(cluster.comment_ids)
    ensure_unique(labeled_comments, "comments across ground truth clusters")
