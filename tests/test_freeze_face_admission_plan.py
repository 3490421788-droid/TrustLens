import hashlib
from pathlib import Path
from typing import Any

import pytest

from scripts.freeze_face_admission_plan import (
    APPROVAL_TEXT_SHA256,
    APPROVED_CASES,
    freeze,
)


def test_frozen_a_csv_fingerprint() -> None:
    path = (
        Path(__file__).resolve().parents[1]
        / "docs/reviews/a-face-admission-metadata-2026-09-14/split-decisions.csv"
    )
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == APPROVAL_TEXT_SHA256


def fixture() -> tuple[dict[str, Any], list[dict[str, str]]]:
    ids = sorted(APPROVED_CASES) + [f"other_{i}" for i in range(35)]
    cases = [
        {
            "case_id": case_id,
            "person_group": f"person_{i % 31}",
            "split_approval_pending": case_id in APPROVED_CASES,
            "approved_split": None if case_id in APPROVED_CASES else "train",
            "approved_split_frozen": case_id not in APPROVED_CASES,
            "label": "indeterminate",
            "label_quality": "weak",
            "formal_metric_eligible": False,
            "formal_admission": False,
            "reviewed_at": "2026-09-14T01:00:00+08:00",
            "allowed_uses": ["internal_training_unlabeled"],
        }
        for i, case_id in enumerate(ids)
    ]
    approvals = [
        {
            "case_id": row["case_id"],
            "person_group": row["person_group"],
            "decision": "APPROVED_WITH_RESTRICTIONS",
            "split": "train",
            "split_frozen": "true",
            "label": "indeterminate",
            "label_strength": "weak",
            "formal_metric_eligible": "false",
            "reviewer_role": "member_a_independent",
            "reviewed_at": "2026-09-14T02:00:00+08:00",
            "usage_restrictions": "no_metrics;privacy_history_required",
        }
        for row in cases[:5]
    ]
    return {"cases": cases}, approvals


def test_freeze_preserves_uses_and_original_plan() -> None:
    plan, approvals = fixture()
    result = freeze(plan, approvals)
    assert result["split_approval_pending_count"] == 0
    assert result["train_split_frozen_count"] == 40
    assert result["formal_new_cases"] == 0
    assert plan["cases"][0]["split_approval_pending"]
    assert result["cases"][0]["allowed_uses"] == plan["cases"][0]["allowed_uses"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("split", "test"),
        ("split_frozen", "false"),
        ("formal_metric_eligible", "true"),
        ("person_group", "different"),
        ("reviewed_at", "2026-09-14T02:00:00"),
        ("usage_restrictions", ""),
    ],
)
def test_rejects_invalid_approval(field: str, value: str) -> None:
    plan, approvals = fixture()
    approvals[0][field] = value
    with pytest.raises(ValueError):
        freeze(plan, approvals)


def test_rejects_duplicate_approval() -> None:
    plan, approvals = fixture()
    approvals[1] = approvals[0]
    with pytest.raises(ValueError, match="EXACT_FIVE"):
        freeze(plan, approvals)
