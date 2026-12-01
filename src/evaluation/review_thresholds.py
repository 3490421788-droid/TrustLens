"""Offline review-collection threshold diagnostics, never formal calibration."""

from __future__ import annotations

import math
from collections import Counter
from typing import Literal, TypedDict

from pydantic import Field, model_validator

from src.schemas.common import NonEmptyStr, StrictModel


class ReviewScoreObservation(StrictModel):
    schema_version: Literal["1.0"]
    sample_id: NonEmptyStr
    group_id: NonEmptyStr
    split: Literal["validation", "test"]
    source_domain: Literal["synthetic", "real"]
    diagnostic_label: Literal["normal", "anomalous", "indeterminate"]
    cohort: Literal["routine", "normal_promotion", "other"]
    score: float | None = Field(strict=True, ge=0.0, le=1.0, allow_inf_nan=False)
    model_revision: NonEmptyStr
    score_version: NonEmptyStr
    dataset_version: NonEmptyStr

    @model_validator(mode="after")
    def validate_promotion_label(self) -> ReviewScoreObservation:
        if self.cohort == "normal_promotion" and self.diagnostic_label != "normal":
            raise ValueError("normal_promotion requires a normal diagnostic label")
        return self


class ThresholdMetrics(TypedDict):
    sample_count: int
    group_count: int
    indeterminate_count: int
    abstention_count: int
    coverage: float | None
    tp: int
    fp: int
    tn: int
    fn: int
    false_positive_rate: float | None
    recall: float | None
    flag_rate_over_all_normal: float | None
    abstained_normal_count: int


class ThresholdCandidate(TypedDict):
    threshold: float
    validation: ThresholdMetrics
    validation_normal_promotion: ThresholdMetrics
    eligible: bool


def _metrics(
    rows: tuple[ReviewScoreObservation, ...], threshold: float
) -> ThresholdMetrics:
    determinate = tuple(row for row in rows if row.diagnostic_label != "indeterminate")
    scored = tuple(row for row in determinate if row.score is not None)
    normal = tuple(row for row in scored if row.diagnostic_label == "normal")
    anomalous = tuple(row for row in scored if row.diagnostic_label == "anomalous")
    fp = sum(row.score is not None and row.score >= threshold for row in normal)
    tp = sum(row.score is not None and row.score >= threshold for row in anomalous)
    total_normal = sum(row.diagnostic_label == "normal" for row in determinate)
    return {
        "sample_count": len(rows),
        "group_count": len({row.group_id for row in rows}),
        "indeterminate_count": len(rows) - len(determinate),
        "abstention_count": len(determinate) - len(scored),
        "coverage": len(scored) / len(determinate) if determinate else None,
        "tp": tp,
        "fp": fp,
        "tn": len(normal) - fp,
        "fn": len(anomalous) - tp,
        "false_positive_rate": fp / len(normal) if normal else None,
        "recall": tp / len(anomalous) if anomalous else None,
        "flag_rate_over_all_normal": fp / total_normal if total_normal else None,
        "abstained_normal_count": total_normal - len(normal),
    }


def build_review_threshold_diagnostics(
    observations: tuple[ReviewScoreObservation, ...],
    *,
    thresholds: tuple[float, ...] = (0.25, 0.5, 0.75),
    max_validation_fpr: float = 0.1,
) -> dict[str, object]:
    """Select a candidate on validation only; report test once at that threshold."""
    if not observations:
        raise ValueError("score observations must not be empty")
    if len({row.sample_id for row in observations}) != len(observations):
        raise ValueError("duplicate sample_id")
    if (
        len(
            {
                (row.model_revision, row.score_version, row.dataset_version)
                for row in observations
            }
        )
        != 1
    ):
        raise ValueError(
            "model_revision, score_version and dataset_version must be identical"
        )
    if not thresholds or any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or not 0 <= value <= 1
        for value in thresholds
    ):
        raise ValueError("thresholds must be finite numbers in [0, 1]")
    if (
        isinstance(max_validation_fpr, bool)
        or not math.isfinite(max_validation_fpr)
        or not 0 <= max_validation_fpr <= 1
    ):
        raise ValueError("max_validation_fpr must be a finite number in [0, 1]")
    validation = tuple(row for row in observations if row.split == "validation")
    test = tuple(row for row in observations if row.split == "test")
    if {row.group_id for row in validation} & {row.group_id for row in test}:
        raise ValueError("group_id leakage between validation and test")
    promotion_validation = tuple(
        row for row in validation if row.cohort == "normal_promotion"
    )
    candidates: list[ThresholdCandidate] = []
    feasible: list[ThresholdCandidate] = []
    for threshold in sorted(set(thresholds)):
        overall = _metrics(validation, threshold)
        promotion = _metrics(promotion_validation, threshold)
        eligible = (
            overall["coverage"] == 1.0
            and overall["false_positive_rate"] is not None
            and overall["recall"] is not None
            and promotion["false_positive_rate"] is not None
            and overall["false_positive_rate"] <= max_validation_fpr
            and promotion["false_positive_rate"] <= max_validation_fpr
        )
        candidate: ThresholdCandidate = {
            "threshold": threshold,
            "validation": overall,
            "validation_normal_promotion": promotion,
            "eligible": eligible,
        }
        candidates.append(candidate)
        if eligible:
            feasible.append(candidate)
    selected = (
        max(
            feasible,
            key=lambda item: (
                item["validation"]["recall"] or 0.0,
                -(item["validation"]["false_positive_rate"] or 0.0),
                item["threshold"],
            ),
        )
        if feasible
        else None
    )
    candidate_threshold = selected["threshold"] if selected else None
    test_metrics = None
    if candidate_threshold is not None:
        test_metrics = {
            "overall": _metrics(test, candidate_threshold),
            "normal_promotion": _metrics(
                tuple(row for row in test if row.cohort == "normal_promotion"),
                candidate_threshold,
            ),
            "by_source_domain": {
                domain: _metrics(
                    tuple(row for row in test if row.source_domain == domain),
                    candidate_threshold,
                )
                for domain in sorted({row.source_domain for row in test})
            },
        }
    return {
        "schema_version": "review_threshold_diagnostics_1.0",
        "unit": "review_collection",
        "report_type": "candidate_diagnostics_only",
        "formal_metric_status": "blocked",
        "runtime_threshold_changed": False,
        "model_revision": observations[0].model_revision,
        "score_version": observations[0].score_version,
        "dataset_version": observations[0].dataset_version,
        "source_domains": dict(
            sorted(Counter(row.source_domain for row in observations).items())
        ),
        "max_validation_fpr": max_validation_fpr,
        "selection_status": "candidate_found" if selected else "blocked",
        "selection_requirements": [
            "Both diagnostic classes in scored validation, including normal promotion negatives.",
            "Full determinate validation score coverage and both validation FPR caps satisfied.",
        ],
        "selection_rule": "validation recall descending, FPR ascending, threshold descending; test never tunes",
        "candidate_threshold": candidate_threshold,
        "validation_candidates": candidates,
        "test_at_candidate": test_metrics,
        "limitations": [
            "Diagnostic labels are not approved EvaluationGroundTruth and do not prove authenticity.",
            "Synthetic diagnostics do not establish real-domain accuracy or calibrated probabilities.",
            "FPR/recall exclude missing scores; abstention and coverage are reported separately.",
            "Collection-level labels are not per-comment or per-cluster authenticity labels.",
            "Group-disjoint splitting alone does not prove adequate size, independence or confidence intervals.",
        ],
    }
