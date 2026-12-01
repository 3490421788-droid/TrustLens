"""融合层输出的结构化 Report。"""

from __future__ import annotations

from typing import Self

from pydantic import model_validator

from .common import (
    DimensionStatus,
    EvidenceStrength,
    InputQuality,
    NonEmptyStr,
    NonNegativeInt,
    ReportDimension,
    RiskVerdict,
    SchemaVersion,
    StrictModel,
    UnitScore,
    ensure_unique,
)


class ReportOverall(StrictModel):
    verdict: RiskVerdict
    risk_score: UnitScore
    evidence_sufficiency: EvidenceStrength
    input_quality: InputQuality
    fusion_version: NonEmptyStr


class DimensionResult(StrictModel):
    dimension: ReportDimension
    status: DimensionStatus
    risk_score: UnitScore | None
    evidence_ids: tuple[NonEmptyStr, ...]
    summary: NonEmptyStr
    limitations: tuple[NonEmptyStr, ...]

    @model_validator(mode="after")
    def validate_status_payload(self) -> Self:
        ensure_unique(self.evidence_ids, "evidence_ids")
        ensure_unique(self.limitations, "limitations")
        if self.status is DimensionStatus.COMPLETED:
            if self.risk_score is None or not self.evidence_ids:
                raise ValueError(
                    "completed dimension requires risk_score and evidence_ids"
                )
        elif self.status is DimensionStatus.UNAVAILABLE and (
            self.risk_score is not None or self.evidence_ids
        ):
            raise ValueError(
                "unavailable dimension requires null risk_score and empty evidence_ids"
            )
        return self


class Report(StrictModel):
    schema_version: SchemaVersion
    report_id: NonEmptyStr
    case_id: NonEmptyStr
    run_id: NonEmptyStr
    overall: ReportOverall
    dimensions: tuple[DimensionResult, ...]
    supporting_evidence_ids: tuple[NonEmptyStr, ...]
    conflicting_evidence_ids: tuple[NonEmptyStr, ...]
    missing_information: tuple[NonEmptyStr, ...]
    recommendations: tuple[NonEmptyStr, ...]
    limitations: tuple[NonEmptyStr, ...]
    duration_ms: NonNegativeInt

    @model_validator(mode="after")
    def validate_report_consistency(self) -> Self:
        actual_dimensions = [item.dimension for item in self.dimensions]
        if len(actual_dimensions) != len(set(actual_dimensions)):
            raise ValueError("dimensions must not contain duplicate values")
        if set(actual_dimensions) != set(ReportDimension):
            raise ValueError(
                "dimensions must contain each report dimension exactly once"
            )

        ensure_unique(self.supporting_evidence_ids, "supporting_evidence_ids")
        ensure_unique(self.conflicting_evidence_ids, "conflicting_evidence_ids")
        overlap = set(self.supporting_evidence_ids) & set(self.conflicting_evidence_ids)
        if overlap:
            raise ValueError(
                "supporting_evidence_ids and conflicting_evidence_ids must not overlap"
            )

        ensure_unique(self.missing_information, "missing_information")
        ensure_unique(self.recommendations, "recommendations")
        ensure_unique(self.limitations, "limitations")
        return self
