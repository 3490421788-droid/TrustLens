import csv
import json
from pathlib import Path

import pytest

from scripts.validate_comment_adjudication_return import validate_return


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def valid_files(tmp_path: Path) -> tuple[Path, Path, Path]:
    candidates = tmp_path / "candidates.csv"
    products = tmp_path / "products.csv"
    clusters = tmp_path / "clusters.csv"
    write_csv(
        candidates,
        [
            {"comment_id": "c1", "product_id": "p1"},
            {"comment_id": "c2", "product_id": "p1"},
        ],
    )
    write_csv(
        products,
        [
            {
                "product_id": "p1",
                "decision": "admit_internal_calibration",
                "decision_basis": "source and use reviewed",
                "reviewer_role": "A",
                "reviewed_at": "2026-09-13T13:00:00+08:00",
            }
        ],
    )
    write_csv(
        clusters,
        [
            {
                "cluster_id": "cluster_1",
                "product_id": "p1",
                "comment_ids_json": json.dumps(["c1", "c2"]),
                "verdict": "organic",
                "has_account_behavior_features": "true",
                "label_basis_json": json.dumps(["account history reviewed"]),
                "evidence_refs_json": json.dumps(["evidence:1"]),
                "created_by_role": "B",
                "reviewed_by_role": "A",
                "review_status": "approved",
                "reviewed_at": "2026-09-13T13:00:00+08:00",
            }
        ],
    )
    return candidates, products, clusters


def validate(paths: tuple[Path, Path, Path]) -> dict[str, object]:
    return validate_return(
        candidates_path=paths[0], product_decisions_path=paths[1], clusters_path=paths[2]
    )


def test_valid_return_closes_all_candidates(tmp_path: Path) -> None:
    result = validate(valid_files(tmp_path))
    assert result["status"] == "passed"
    assert result["candidate_count"] == 2
    assert result["formal_calibration_unlocked"] is False


def test_missing_comment_is_rejected(tmp_path: Path) -> None:
    paths = valid_files(tmp_path)
    rows = list(csv.DictReader(paths[2].open(encoding="utf-8-sig")))
    rows[0]["comment_ids_json"] = json.dumps(["c1"])
    write_csv(paths[2], rows)
    with pytest.raises(ValueError, match="COMMENT_COVERAGE_GAP:1"):
        validate(paths)


def test_determinate_label_requires_behavior_evidence(tmp_path: Path) -> None:
    paths = valid_files(tmp_path)
    rows = list(csv.DictReader(paths[2].open(encoding="utf-8-sig")))
    rows[0]["has_account_behavior_features"] = "false"
    write_csv(paths[2], rows)
    with pytest.raises(ValueError, match="DETERMINATE_LABEL_WITHOUT_BEHAVIOR_EVIDENCE"):
        validate(paths)


def test_review_must_be_independent(tmp_path: Path) -> None:
    paths = valid_files(tmp_path)
    rows = list(csv.DictReader(paths[2].open(encoding="utf-8-sig")))
    rows[0]["reviewed_by_role"] = "B"
    write_csv(paths[2], rows)
    with pytest.raises(ValueError, match="INDEPENDENT_REVIEW_INVALID"):
        validate(paths)
