import hashlib
import json
from pathlib import Path

import pytest

from scripts.validate_comment_adjudication_return import validate_governance


def inputs(tmp_path: Path) -> tuple[Path, list[dict[str, str]], Path, dict]:
    source = tmp_path / "candidates.csv"
    source.write_bytes(b"frozen candidates")
    candidates = [
        {"product_id": "p1", "reviewer_ref": "r1"},
        {"product_id": "p2", "reviewer_ref": "r1"},
    ]
    governance = {
        "schema_version": "comment_return_governance_v1",
        "candidate_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "products": [
            {
                "product_id": product,
                "constraint_group": "g1",
                "split": "validation",
                "split_frozen": True,
                "permission_status": "verified",
                "allow_internal_calibration": True,
                "permission_evidence_sha256": "a" * 64,
                "created_by_role": "B",
                "reviewed_by_role": "A",
                "reviewed_at": "2026-09-13T16:00:00+08:00",
            }
            for product in ("p1", "p2")
        ],
    }
    path = tmp_path / "governance.json"
    return source, candidates, path, governance


def validate(case: tuple, admitted: set[str] | None = None) -> None:
    source, candidates, path, governance = case
    path.write_text(json.dumps(governance), encoding="utf-8")
    validate_governance(source, candidates, admitted or {"p1"}, path)


def test_complete_governance_passes(tmp_path: Path) -> None:
    validate(inputs(tmp_path))


def test_changed_candidate_bytes_rejected(tmp_path: Path) -> None:
    case = inputs(tmp_path)
    case[0].write_bytes(b"changed")
    with pytest.raises(ValueError, match="HASH_MISMATCH"):
        validate(case)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("permission_status", "pending"),
        ("allow_internal_calibration", False),
        ("permission_evidence_sha256", "bad"),
        ("reviewed_by_role", "B"),
        ("reviewed_at", "2026-09-13"),
        ("split_frozen", False),
    ],
)
def test_unapproved_governance_rejected(
    tmp_path: Path, field: str, value: object
) -> None:
    case = inputs(tmp_path)
    case[3]["products"][0][field] = value
    with pytest.raises(ValueError, match="WITHOUT_APPROVED_GOVERNANCE"):
        validate(case)


def test_group_split_leakage_rejected(tmp_path: Path) -> None:
    case = inputs(tmp_path)
    case[3]["products"][1]["split"] = "test"
    with pytest.raises(ValueError, match="GROUP_SPLIT_LEAKAGE"):
        validate(case)


def test_reviewer_leakage_rejected_even_if_groups_lie(tmp_path: Path) -> None:
    case = inputs(tmp_path)
    case[3]["products"][1].update(split="test", constraint_group="g2")
    with pytest.raises(ValueError, match="REVIEWER_SPLIT_LEAKAGE"):
        validate(case)


def test_missing_product_decision_rejected(tmp_path: Path) -> None:
    case = inputs(tmp_path)
    case[3]["products"].pop()
    with pytest.raises(ValueError, match="COVERAGE_MISMATCH"):
        validate(case)
