"""Bind diagnostic score observations to immutable Case/Run/Evidence facts."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from src.adapters.base import AdapterError, validate_evidence_artifacts
from src.review_forensics.analyzer import ReviewForensicsResult
from src.schemas import (
    Case,
    Evidence,
    Run,
    validate_evidence_context,
    validate_run_evidence_references,
)
from src.schemas.case import Comment

from .review_thresholds import ReviewScoreObservation


@dataclass(frozen=True)
class ReviewScoreExport:
    observation: ReviewScoreObservation
    run_id: str
    evidence_id: str | None
    abstention_reasons: tuple[str, ...]
    version_verified: bool
    raw_artifact_sha256: str | None


def _comment_bytes(comment: Comment) -> bytes:
    return (
        json.dumps(
            comment.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode()


def export_review_score(
    *,
    case: Case,
    run: Run,
    evidence: tuple[Evidence, ...],
    artifact_root: Path,
    assignment: ReviewScoreObservation,
) -> ReviewScoreExport:
    """Export one collection score; diagnostic assignments never approve labels."""
    if assignment.sample_id != case.case_id or assignment.score is not None:
        raise ValueError("assignment must match Case and contain score=null")
    if assignment.source_domain == "real" and any(
        marker in case.source_type.lower()
        for marker in ("fixture", "synthetic", "smoke")
    ):
        raise ValueError("synthetic/fixture Case cannot be assigned real source_domain")
    if run.status.value not in {"completed", "partial_failed", "failed"}:
        raise ValueError("only terminal Run snapshots can export scores")
    validate_evidence_context(case, run, evidence)
    validate_run_evidence_references(run, evidence)
    output_ids = [item for module in run.modules for item in module.output_evidence_ids]
    if len(set(output_ids)) != len(output_ids) or set(output_ids) != {
        item.evidence_id for item in evidence
    }:
        raise ValueError("Evidence must have exactly one module output owner")
    module = next(
        (item for item in run.modules if item.module_name == "review_forensics"), None
    )
    review = tuple(item for item in evidence if item.dimension == "review_forensics")
    if len(review) > 1:
        raise ValueError("ambiguous review Evidence")
    if review and (
        module is None or module.output_evidence_ids != (review[0].evidence_id,)
    ):
        raise ValueError("review Evidence must be owned by review_forensics module")
    if module is None or not review:
        if module is not None and module.output_evidence_ids:
            raise ValueError("review module outputs non-review Evidence")
        reason = (
            "missing_review_module" if module is None else "missing_review_evidence"
        )
        if module is not None and module.status.value in {
            "failed",
            "timed_out",
            "skipped",
        }:
            reason = f"review_module_{module.status.value}"
        missing_reasons = [reason]
        if run.runtime_profile.value == "local_fixture":
            missing_reasons.append("fixture_runtime")
        if run.status.value == "failed":
            missing_reasons.append("run_failed")
        if module is not None and module.fallback_used:
            missing_reasons.append("review_fallback")
        if module is not None and module.is_precomputed:
            missing_reasons.append("precomputed_review")
        return ReviewScoreExport(
            assignment, run.run_id, None, tuple(missing_reasons), False, None
        )
    item = review[0]
    if (
        item.producer.method,
        item.producer.model_name,
        item.producer.preprocess_version,
    ) != (
        "bge_m3_hdbscan_review_forensics_v1",
        "BGE-M3 + HDBSCAN",
        "review_nfkc_whitespace_punctuation_localization_v3",
    ):
        raise ValueError("unsupported review score producer")
    if (item.producer.model_revision, item.score.threshold_version) != (
        assignment.model_revision,
        assignment.score_version,
    ):
        raise ValueError("review model/score version does not match assignment")
    comment_payloads = {
        comment.comment_id: _comment_bytes(comment) for comment in case.comments
    }
    expected_refs = {
        identifier: hashlib.sha256(data).hexdigest()
        for identifier, data in comment_payloads.items()
    }
    actual_refs = {
        ref.target_id: ref.sha256
        for ref in item.provenance.source_refs
        if ref.target_type.value == "comment"
    }
    if (
        len(actual_refs) != len(item.provenance.source_refs)
        or actual_refs != expected_refs
    ):
        raise ValueError("comment source references do not match Case bytes")
    digest = hashlib.sha256()
    for identifier in sorted(comment_payloads):
        digest.update(comment_payloads[identifier])
    if digest.hexdigest() != item.provenance.input_sha256:
        raise ValueError("comment collection input SHA-256 mismatch")
    try:
        validate_evidence_artifacts(item, artifact_root)
    except AdapterError as error:
        raise ValueError("review Artifact integrity failed") from error
    raw_artifacts = tuple(
        artifact
        for artifact in item.provenance.artifacts
        if artifact.artifact_id == "art_review_raw_output"
    )
    if (
        len(raw_artifacts) != 1
        or raw_artifacts[0].media_type != "application/json"
        or raw_artifacts[0].kind.value != "raw_output"
    ):
        raise ValueError("one review raw JSON artifact is required")
    raw_artifact = raw_artifacts[0]
    raw_path = (artifact_root / raw_artifact.path).resolve()
    if not raw_path.is_relative_to(artifact_root.resolve()):
        raise ValueError("raw artifact escapes artifact_root")
    with raw_path.open("rb") as stream:
        raw_bytes = stream.read(64 * 1024 * 1024 + 1)
    if (
        len(raw_bytes) > 64 * 1024 * 1024
        or hashlib.sha256(raw_bytes).hexdigest() != raw_artifact.sha256
    ):
        raise ValueError("review raw byte snapshot size/hash mismatch")
    raw = ReviewForensicsResult.model_validate_json(raw_bytes)
    partition_ids = [
        identifier for cluster in raw.clusters for identifier in cluster.comment_ids
    ] + list(raw.noise_comment_ids)
    if len(set(partition_ids)) != len(partition_ids) or set(partition_ids) != set(
        comment_payloads
    ):
        raise ValueError(
            "review raw cluster/noise partition does not match Case comments"
        )
    for identifiers in (
        raw.suspicious_comment_ids,
        raw.duplicate_comment_ids,
        raw.burst_comment_ids,
    ):
        if not set(identifiers).issubset(comment_payloads):
            raise ValueError("review raw signal references missing Case comments")
    if (
        raw.risk_score,
        raw.raw_score,
        raw.input_quality,
        raw.evidence_strength,
        raw.comment_count,
    ) != (
        item.score.risk_score,
        item.score.raw_score,
        item.score.input_quality.value,
        item.score.evidence_strength.value,
        len(case.comments),
    ):
        raise ValueError("review raw statistics contradict Evidence/Case")
    reasons = []
    if run.runtime_profile.value == "local_fixture":
        reasons.append("fixture_runtime")
    if run.status.value == "failed":
        reasons.append("run_failed")
    if module.status.value != "completed" or module.fallback_used:
        reasons.append("review_module_not_completed_without_fallback")
    if module.is_precomputed:
        reasons.append("precomputed_review")
    if item.score.input_quality.value != "acceptable":
        reasons.append("review_input_not_acceptable")
    if item.score.evidence_strength.value == "low":
        reasons.append("low_review_evidence_strength")
    if item.relation.status.value in {"insufficient", "unavailable", "unknown"}:
        reasons.append("insufficient_review_relation")
    observation = ReviewScoreObservation.model_validate(
        {
            **assignment.model_dump(mode="json"),
            "score": None if reasons else item.score.risk_score,
        }
    )
    return ReviewScoreExport(
        observation,
        run.run_id,
        item.evidence_id,
        tuple(reasons),
        True,
        raw_artifact.sha256,
    )
