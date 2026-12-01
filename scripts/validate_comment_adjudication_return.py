"""Validate A's structured return for the real-comment candidate package."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
from datetime import datetime
from pathlib import Path

PRODUCT_DECISIONS = {"admit_internal_calibration", "retain_unlabeled", "exclude"}
VERDICTS = {"organic", "coordinated", "indeterminate"}


def validate_governance(
    candidates_path: Path,
    candidates: list[dict[str, str]],
    admitted_products: set[str],
    governance_path: Path,
    *,
    candidate_payload: bytes | None = None,
) -> None:
    """Bind reviewed bytes, permissions and connected split constraints."""
    governance = json.loads(governance_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(
        candidates_path.read_bytes() if candidate_payload is None else candidate_payload
    ).hexdigest()
    if governance.get("candidate_sha256") != digest:
        raise ValueError("GOVERNANCE_CANDIDATE_HASH_MISMATCH")
    if governance.get("schema_version") != "comment_return_governance_v1":
        raise ValueError("GOVERNANCE_SCHEMA_INVALID")
    rows = governance.get("products", [])
    by_product = {row["product_id"]: row for row in rows}
    products = {row["product_id"] for row in candidates}
    if len(rows) != len(by_product) or set(by_product) != products:
        raise ValueError("GOVERNANCE_PRODUCT_COVERAGE_MISMATCH")
    constraint_splits: dict[str, set[str | None]] = {}
    reviewer_splits: dict[str, set[str | None]] = {}
    for product_id, row in by_product.items():
        split = row.get("split")
        group = row.get("constraint_group")
        if split not in {None, "train", "validation", "test"} or not group:
            raise ValueError("GOVERNANCE_SPLIT_OR_GROUP_INVALID")
        constraint_splits.setdefault(group, set()).add(split)
        if product_id in admitted_products and (
            row.get("permission_status") != "verified"
            or row.get("allow_internal_calibration") is not True
            or re.fullmatch(r"[0-9a-f]{64}", row.get("permission_evidence_sha256", ""))
            is None
            or not row.get("created_by_role")
            or not row.get("reviewed_by_role")
            or row["created_by_role"] == row["reviewed_by_role"]
            or not is_timezone_aware(row.get("reviewed_at", ""))
            or split is None
            or row.get("split_frozen") is not True
        ):
            raise ValueError("ADMITTED_PRODUCT_WITHOUT_APPROVED_GOVERNANCE")
    for candidate in candidates:
        reviewer = candidate.get("reviewer_ref")
        if not reviewer:
            raise ValueError("GOVERNANCE_REVIEWER_CONSTRAINT_MISSING")
        split = by_product[candidate["product_id"]].get("split")
        reviewer_splits.setdefault(reviewer, set()).add(split)
    if any(len(splits) > 1 for splits in constraint_splits.values()):
        raise ValueError("GOVERNANCE_GROUP_SPLIT_LEAKAGE")
    if any(len(splits) > 1 for splits in reviewer_splits.values()):
        raise ValueError("GOVERNANCE_REVIEWER_SPLIT_LEAKAGE")


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def parse_json_list(value: str, field: str) -> list[str]:
    try:
        result = json.loads(value)
    except json.JSONDecodeError as error:
        raise ValueError(f"{field}_INVALID_JSON") from error
    if (
        not isinstance(result, list)
        or any(not isinstance(item, str) or not item for item in result)
        or len(set(result)) != len(result)
    ):
        raise ValueError(f"{field}_INVALID_LIST")
    return result


def is_timezone_aware(value: str) -> bool:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def validate_return(
    *,
    candidates_path: Path,
    product_decisions_path: Path,
    clusters_path: Path,
    governance_path: Path | None = None,
) -> dict[str, object]:
    candidate_payload = candidates_path.read_bytes()
    candidates = list(
        csv.DictReader(io.StringIO(candidate_payload.decode("utf-8-sig"), newline=""))
    )
    candidate_products = {row["comment_id"]: row["product_id"] for row in candidates}
    if len(candidate_products) != len(candidates):
        raise ValueError("CANDIDATE_COMMENT_ID_DUPLICATE")
    products = set(candidate_products.values())

    product_rows = read_csv(product_decisions_path)
    product_ids = [row.get("product_id", "") for row in product_rows]
    if len(set(product_ids)) != len(product_ids) or set(product_ids) != products:
        raise ValueError("PRODUCT_DECISION_COVERAGE_MISMATCH")
    admitted_products: set[str] = set()
    for row in product_rows:
        product_id = row["product_id"]
        decision = row.get("decision", "")
        if decision not in PRODUCT_DECISIONS:
            raise ValueError(f"PRODUCT_DECISION_INVALID:{product_id}")
        if not row.get("decision_basis"):
            raise ValueError(f"PRODUCT_DECISION_BASIS_MISSING:{product_id}")
        if not row.get("reviewer_role") or not is_timezone_aware(
            row.get("reviewed_at", "")
        ):
            raise ValueError(f"PRODUCT_REVIEW_METADATA_INVALID:{product_id}")
        if decision == "admit_internal_calibration":
            admitted_products.add(product_id)

    cluster_rows = read_csv(clusters_path)
    cluster_ids: set[str] = set()
    covered_comments: set[str] = set()
    verdict_counts = {verdict: 0 for verdict in VERDICTS}
    for row in cluster_rows:
        cluster_id = row.get("cluster_id", "")
        if not cluster_id or cluster_id in cluster_ids:
            raise ValueError("CLUSTER_ID_INVALID_OR_DUPLICATE")
        cluster_ids.add(cluster_id)
        product_id = row.get("product_id", "")
        if product_id not in products:
            raise ValueError(f"CLUSTER_PRODUCT_INVALID:{cluster_id}")
        comment_ids = parse_json_list(row.get("comment_ids_json", ""), "COMMENT_IDS")
        if not comment_ids:
            raise ValueError(f"CLUSTER_COMMENTS_EMPTY:{cluster_id}")
        for comment_id in comment_ids:
            if candidate_products.get(comment_id) != product_id:
                raise ValueError(f"CLUSTER_COMMENT_PRODUCT_MISMATCH:{cluster_id}")
            if comment_id in covered_comments:
                raise ValueError(f"COMMENT_LABELED_TWICE:{comment_id}")
            covered_comments.add(comment_id)
        verdict = row.get("verdict", "")
        if verdict not in VERDICTS:
            raise ValueError(f"CLUSTER_VERDICT_INVALID:{cluster_id}")
        verdict_counts[verdict] += 1
        behavior_features = row.get("has_account_behavior_features", "").lower()
        basis = parse_json_list(row.get("label_basis_json", ""), "LABEL_BASIS")
        evidence_refs = parse_json_list(
            row.get("evidence_refs_json", ""), "EVIDENCE_REFS"
        )
        if verdict != "indeterminate" and (
            behavior_features != "true" or not basis or not evidence_refs
        ):
            raise ValueError(
                f"DETERMINATE_LABEL_WITHOUT_BEHAVIOR_EVIDENCE:{cluster_id}"
            )
        if product_id not in admitted_products and verdict != "indeterminate":
            raise ValueError(f"DETERMINATE_LABEL_ON_NON_ADMITTED_PRODUCT:{cluster_id}")
        creator = row.get("created_by_role", "")
        reviewer = row.get("reviewed_by_role", "")
        if not creator or not reviewer or creator == reviewer:
            raise ValueError(f"INDEPENDENT_REVIEW_INVALID:{cluster_id}")
        if row.get("review_status") != "approved" or not is_timezone_aware(
            row.get("reviewed_at", "")
        ):
            raise ValueError(f"CLUSTER_REVIEW_METADATA_INVALID:{cluster_id}")

    missing = set(candidate_products) - covered_comments
    if missing:
        raise ValueError(f"COMMENT_COVERAGE_GAP:{len(missing)}")
    if covered_comments - set(candidate_products):
        raise ValueError("UNKNOWN_COMMENT_COVERAGE")
    if governance_path is not None:
        validate_governance(
            candidates_path,
            candidates,
            admitted_products,
            governance_path,
            candidate_payload=candidate_payload,
        )
    return {
        "schema_version": "comment_adjudication_return_validation_v1",
        "status": "passed",
        "governance_verified": governance_path is not None,
        "candidate_count": len(candidates),
        "product_count": len(products),
        "admitted_product_count": len(admitted_products),
        "cluster_count": len(cluster_rows),
        "verdict_counts": verdict_counts,
        "calibration_input_contract_ready": bool(
            governance_path is not None
            and admitted_products
            and verdict_counts["organic"]
            and verdict_counts["coordinated"]
        ),
        "formal_calibration_unlocked": False,
        "note": "Contract coverage does not prove sample size, license, split sufficiency or calibration quality.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--product-decisions", type=Path, required=True)
    parser.add_argument("--clusters", type=Path, required=True)
    parser.add_argument("--governance", type=Path, required=True)
    args = parser.parse_args()
    result = validate_return(
        candidates_path=args.candidates,
        product_decisions_path=args.product_decisions,
        clusters_path=args.clusters,
        governance_path=args.governance,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
