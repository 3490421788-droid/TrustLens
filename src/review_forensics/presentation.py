"""Structured display semantics for review v3; input scope is not a highlight list."""

from __future__ import annotations

from typing import Any

from src.schemas.case import Comment

from .analyzer import ReviewForensicsResult, normalize_review_text


def build_review_presentation(
    comments: tuple[Comment, ...], result: ReviewForensicsResult
) -> dict[str, Any]:
    ids = [comment.comment_id for comment in comments]
    if len(set(ids)) != len(ids) or len(ids) != result.comment_count:
        raise ValueError("REVIEW_PRESENTATION_INPUT_MISMATCH")
    if result.localization_policy != "review_localization_v3_observable_repetition":
        raise ValueError("REVIEW_PRESENTATION_POLICY_UNSUPPORTED")
    groups: dict[str, list[str]] = {}
    for comment in comments:
        groups.setdefault(normalize_review_text(comment.text), []).append(
            comment.comment_id
        )
    repeated = sorted(sorted(group) for group in groups.values() if len(group) > 1)
    expected = sorted(cid for group in repeated for cid in group)
    if (
        sorted(result.suspicious_comment_ids) != expected
        or sorted(result.duplicate_comment_ids) != expected
    ):
        raise ValueError("REVIEW_PRESENTATION_REASON_MISMATCH")
    return {
        "version": "review_presentation_v1",
        "localization_policy": result.localization_policy,
        "scope": "candidate_signals" if expected else "review_scope_only",
        "reviewed_comment_ids": sorted(ids),
        "highlight_comment_ids": expected,
        "reasons": [
            {"code": "normalized_text_repetition", "comment_ids": group}
            for group in repeated
        ],
        "conclusion": "candidate_repetition_requires_review"
        if expected
        else "insufficient_evidence",
        "score_is_probability": False,
        "coordination_assessed": False,
    }
