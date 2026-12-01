from __future__ import annotations

import pytest

from scripts.prepare_face_admission_plan import prepare


def rows() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    base = [
        {
            "case_id": f"case_{i}",
            "person_group": f"person_{i % 10}",
            "decision": "APPROVED_WITH_RESTRICTIONS",
            "label": "indeterminate",
            "label_quality": "weak",
            "split": "train",
            "split_frozen": "True",
            "reviewer_role": "member_a_independent",
            "reviewed_at": "2026-09-14T01:00:00+08:00",
            "allowed_uses": "internal_training_unlabeled",
            "notes": "restricted",
        }
        for i in range(40)
    ]
    closure = [dict(row, split="", split_frozen="False") for row in base[:5]]
    return base, closure


def test_plan_preserves_approval_boundary() -> None:
    result = prepare(*rows())
    assert result["split_approval_pending_count"] == 5
    assert result["formal_new_cases"] == 0
    assert all(not row["formal_metric_eligible"] for row in result["cases"])


@pytest.mark.parametrize(
    "field,value",
    [
        ("label", "normal"),
        ("person_group", "other"),
        ("split", "test"),
        ("reviewed_at", "2026-09-14T01:00:00"),
    ],
)
def test_plan_rejects_invalid_closure(field: str, value: str) -> None:
    base, closure = rows()
    closure[0][field] = value
    with pytest.raises(ValueError):
        prepare(base, closure)


def test_plan_rejects_duplicate() -> None:
    base, closure = rows()
    closure[1] = closure[0]
    with pytest.raises(ValueError, match="DUPLICATE"):
        prepare(base, closure)
