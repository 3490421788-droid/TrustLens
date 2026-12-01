"""Create a non-approving governance overlay for A's formal data re-audit."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def governed_rows(index: list[dict[str, Any]], domain: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in index:
        rows.append(
            {
                "domain": domain,
                "case_id": item["sample_id"],
                "source_group": item["group_id"],
                "declared_uses": [
                    "internal_training",
                    "competition_testing",
                    "competition_demo_video_ppt_live",
                    "public_redistribution",
                ],
                "permission_basis": "user_statement_all_uses",
                "permission_status": "pending_A_independent_verification",
                "created_by_role": "B_material_preparer",
                "reviewed_by_role": None,
                "reviewed_at": None,
                "label": "indeterminate",
                "label_quality": "weak",
                "formal_admission": False,
                "split": None,
                "split_frozen": False,
            }
        )
    return rows


def build_governance(
    *,
    product_index: Path,
    synthetic_index: Path,
    image25_index: Path,
    comment_evidence: Path,
    permission_declaration: Path,
    output_root: Path,
) -> dict[str, Any]:
    if output_root.exists():
        raise FileExistsError(f"OUTPUT_ALREADY_EXISTS:{output_root}")
    product = load(product_index)
    synthetic = load(synthetic_index)
    image25 = load(image25_index)
    comments = load(comment_evidence)
    if (len(product), len(synthetic), len(image25)) != (24, 22, 8):
        raise ValueError("DOMAIN_CASE_COUNT_MISMATCH")
    product_rows = governed_rows(product, "historical_product")
    for row in product_rows:
        if row["source_group"] in {"source_028", "source_041"}:
            row["user_same_physical_object_statement"] = False
            row["conservative_split_constraint_pending_A_review"] = (
                "product_object_028_041"
            )
        if row["source_group"] == "source_032":
            row["category_boundary_statement"] = "作为护肤品"
    synthetic_rows = governed_rows(synthetic, "synthetic")
    image25_rows = governed_rows(image25, "image25")
    for row in synthetic_rows + image25_rows:
        row["undeclared_third_party_material"] = False
        row["permission_basis"] = "user_statement_all_uses_and_no_undeclared_third_party"

    comment_rows: list[dict[str, Any]] = []
    urls = comments["product_business_urls"]
    for product_id in sorted(urls):
        comment_rows.append(
            {
                "product_id": product_id,
                "canonical_urls": urls[product_id],
                "collection_method": "人工手动",
                "collection_date_statement": "2026-09-08",
                "platform_permission_statement": "已取得",
                "permission_attachment": None,
                "permission_status": "pending_A_independent_verification",
                "account_behavior_evidence": None,
                "allowed_label": "indeterminate",
                "label_quality": "weak",
                "formal_admission": False,
                "split": None,
                "split_frozen": False,
            }
        )
    if len(comment_rows) != 9:
        raise ValueError("COMMENT_PRODUCT_COUNT_MUST_EQUAL_9")

    output_root.mkdir(parents=True)
    payload = {
        "schema_version": "formal_data_reaudit_governance_v1",
        "permission_declaration_sha256": sha256(permission_declaration),
        "permission_declaration_scope": "user_statement_not_independent_approval",
        "domains": {
            "historical_product": product_rows,
            "synthetic": synthetic_rows,
            "image25": image25_rows,
            "comments": comment_rows,
        },
        "review_boundary": {
            "formal_admission": False,
            "independent_review_pending": True,
            "manifest_update_allowed": False,
            "split_frozen": False,
            "comment_determinate_labels_allowed": False,
        },
    }
    target = output_root / "domain_governance_DRAFT.json"
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    result = {
        "schema_version": "formal_data_reaudit_governance_receipt_v1",
        "file": target.name,
        "sha256": sha256(target),
        "counts": {
            "historical_product_cases": len(product_rows),
            "synthetic_cases": len(synthetic_rows),
            "image25_cases": len(image25_rows),
            "comment_products": len(comment_rows),
        },
        "formal_new_cases": 0,
    }
    (output_root / "receipt.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--product-index", type=Path, required=True)
    parser.add_argument("--synthetic-index", type=Path, required=True)
    parser.add_argument("--image25-index", type=Path, required=True)
    parser.add_argument("--comment-evidence", type=Path, required=True)
    parser.add_argument("--permission-declaration", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    result = build_governance(
        product_index=args.product_index,
        synthetic_index=args.synthetic_index,
        image25_index=args.image25_index,
        comment_evidence=args.comment_evidence,
        permission_declaration=args.permission_declaration,
        output_root=args.output_root,
    )
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
