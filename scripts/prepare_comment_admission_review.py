"""Prepare unlabeled real-review candidates for independent admission review."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

REVIEWER_PATTERN = re.compile(r"^reviewer_[0-9a-f]{20}$")
EXPECTED_COLUMNS = [
    "comment_id",
    "product_id",
    "reviewer_ref",
    "text",
    "rating",
    "review_time",
    "sku",
    "purchase_status",
    "source_platform",
    "source_site",
    "source_ecosystem",
    "source_sku",
    "product_name",
    "source_url_canonical",
    "source_method",
    "collected_at",
    "label",
    "label_basis",
    "permission_status",
    "allowed_use",
    "quality_flags",
]


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def encoded(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def read_csv(payload: bytes) -> tuple[list[str], list[dict[str, str]]]:
    text = payload.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames is None:
        raise ValueError("CSV_HEADER_MISSING")
    return list(reader.fieldnames), list(reader)


def connected_products(rows: list[dict[str, str]]) -> list[list[str]]:
    products = {row["product_id"] for row in rows}
    adjacency: dict[str, set[str]] = {product: set() for product in products}
    by_reviewer: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        by_reviewer[row["reviewer_ref"]].add(row["product_id"])
    for reviewer_products in by_reviewer.values():
        for product in reviewer_products:
            adjacency[product].update(reviewer_products - {product})
    components: list[list[str]] = []
    remaining = set(products)
    while remaining:
        pending = [min(remaining)]
        component: set[str] = set()
        while pending:
            product = pending.pop()
            if product in component:
                continue
            component.add(product)
            pending.extend(adjacency[product] - component)
        remaining -= component
        components.append(sorted(component))
    return sorted(components)


def validate_candidates(
    fieldnames: list[str],
    rows: list[dict[str, str]],
    exclusions: list[dict[str, str]],
) -> dict[str, Any]:
    if fieldnames != EXPECTED_COLUMNS:
        raise ValueError("CANDIDATE_SCHEMA_DRIFT")
    if len(rows) != 835 or len(exclusions) != 15:
        raise ValueError("EXPECTED_835_CANDIDATES_15_EXCLUSIONS")
    ids = [row["comment_id"] for row in rows]
    excluded_ids = [row["comment_id"] for row in exclusions]
    if len(set(ids)) != len(ids) or len(set(excluded_ids)) != len(excluded_ids):
        raise ValueError("COMMENT_ID_DUPLICATE")
    if set(ids) & set(excluded_ids):
        raise ValueError("CANDIDATE_EXCLUSION_OVERLAP")
    for row in rows:
        if row["label"] or row["label_basis"] != "unlabeled_real_review":
            raise ValueError("LABEL_PREPOPULATED")
        if row["permission_status"] != "platform_permission_unverified":
            raise ValueError("PERMISSION_STATUS_DRIFT")
        if row["allowed_use"] != "internal_competition_research_only":
            raise ValueError("ALLOWED_USE_DRIFT")
        if REVIEWER_PATTERN.fullmatch(row["reviewer_ref"]) is None:
            raise ValueError("REVIEWER_NOT_PSEUDONYMIZED")
        parsed = urlsplit(row["source_url_canonical"])
        if not parsed.scheme or not parsed.netloc or parsed.query or parsed.fragment:
            raise ValueError("SOURCE_URL_NOT_CANONICAL")
    reasons = Counter(row["reason"] for row in exclusions)
    if reasons != {"normalized_exact_duplicate": 12, "placeholder_without_review_content": 3}:
        raise ValueError("EXCLUSION_REASON_DRIFT")

    by_reviewer: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        by_reviewer[row["reviewer_ref"]].add(row["product_id"])
    components = connected_products(rows)
    return {
        "candidate_rows": len(rows),
        "excluded_rows": len(exclusions),
        "product_rows": dict(sorted(Counter(row["product_id"] for row in rows).items())),
        "platform_rows": dict(sorted(Counter(row["source_platform"] for row in rows).items())),
        "reviewer_count": len(by_reviewer),
        "multi_product_reviewer_count": sum(len(products) > 1 for products in by_reviewer.values()),
        "missing_review_time_count": sum(not row["review_time"] for row in rows),
        "missing_purchase_status_count": sum(not row["purchase_status"] for row in rows),
        "constraint_components": components,
        "constraint_component_count": len(components),
        "formal_admission": False,
        "labels_present": 0,
    }


def prepare(candidates: Path, exclusions: Path, source_summary: Path, output: Path) -> dict[str, Any]:
    archive_path = output.with_suffix(".zip")
    if output.exists() or archive_path.exists():
        raise FileExistsError("OUTPUT_EXISTS")
    candidate_bytes = candidates.read_bytes()
    exclusion_bytes = exclusions.read_bytes()
    summary = json.loads(source_summary.read_text(encoding="utf-8"))
    if summary["outputs"]["candidates"]["sha256"] != sha256(candidate_bytes):
        raise ValueError("CANDIDATE_SOURCE_HASH_MISMATCH")
    if summary["outputs"]["exclusions"]["sha256"] != sha256(exclusion_bytes):
        raise ValueError("EXCLUSION_SOURCE_HASH_MISMATCH")
    fieldnames, rows = read_csv(candidate_bytes)
    _, excluded_rows = read_csv(exclusion_bytes)
    audit = validate_candidates(fieldnames, rows, excluded_rows)

    products: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        products[row["product_id"]].append(row)
    component_by_product = {
        product: f"comment_constraint_{position:02d}"
        for position, component in enumerate(audit["constraint_components"], start=1)
        for product in component
    }
    product_groups = []
    payloads: dict[str, bytes] = {
        "comments_candidates_v1.csv": candidate_bytes,
        "comments_exclusions_v1.csv": exclusion_bytes,
        "quality_audit.json": encoded(audit),
    }
    for product_id, product_rows in sorted(products.items()):
        first = product_rows[0]
        product_groups.append(
            {
                "product_id": product_id,
                "source_platform": first["source_platform"],
                "source_url_canonical": first["source_url_canonical"],
                "candidate_rows": len(product_rows),
                "constraint_cluster": component_by_product[product_id],
                "formal_admission": False,
                "label_status": "unlabeled",
                "permission_status": "platform_permission_unverified",
                "allowed_use": "internal_competition_research_only",
            }
        )
        payloads[f"groups/{product_id}/REVIEW.md"] = (
            f"# {product_id}\n\n"
            f"平台：{first['source_platform']}；候选评论：{len(product_rows)}；"
            f"约束簇：{component_by_product[product_id]}。\n\n"
            "- 来源页面与采集方法是否可用于内部比赛研究：待复核\n"
            "- 正常促销对照的正向证据与抽样规则：待填写\n"
            "- 协同行为/异常对照所需账号、时间、文本模式证据：待填写\n"
            "- 缺失时间和购买状态的处理：待填写\n"
            "- 是否需要排除额外模板/近重复：待填写\n"
            "- 允许用途、禁止用途、独立审核人及含时区时间：待填写\n\n"
            "不得以高分、相似措辞、密集时间或模型分数单独标真假。当前全部label为空，"
            "只允许内部比赛研究，不得公开展示或再分发评论原文。\n"
        ).encode()
    payloads["product_groups.json"] = encoded(product_groups)
    payloads["README.md"] = (
        "第二批850行原始评论保留不改；本包含835条去昵称/去跟踪参数的无标签候选和"
        "15条排除回执（12规范化重复、3占位）。9个产品因31个跨产品reviewer_ref连接"
        "为2个同split约束簇，仅靠本批不能安全形成train/validation/test三路独立划分。"
        "12条缺review_time、96条缺purchase_status须在审核中处理。正式新增0；"
        "不含原昵称、原始850行快照、图片、模型分数或预填真假标签。\n"
    ).encode()
    receipt_basis = {
        "source_candidate_sha256": sha256(candidate_bytes),
        "source_exclusion_sha256": sha256(exclusion_bytes),
        "files": {
            name: {"size_bytes": len(data), "sha256": sha256(data)}
            for name, data in payloads.items()
        },
        "formal_new_rows": 0,
    }
    payloads["receipt.json"] = encoded(receipt_basis)

    output.mkdir()
    for name, data in payloads.items():
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        if target.read_bytes() != data:
            raise ValueError("OUTPUT_READBACK_FAILED")
    with zipfile.ZipFile(archive_path, "x", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(payloads.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(payloads):
            raise ValueError("ZIP_INTEGRITY_FAILED")
        if any(archive.read(name) != data for name, data in payloads.items()):
            raise ValueError("ZIP_PAYLOAD_MISMATCH")
    result = {
        **audit,
        "zip_name": archive_path.name,
        "zip_size_bytes": archive_path.stat().st_size,
        "zip_sha256": sha256(archive_path.read_bytes()),
        "zip_members": len(payloads),
    }
    with (output / "build_report.json").open("xb") as stream:
        stream.write(encoded(result))
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--exclusions", type=Path, required=True)
    parser.add_argument("--source-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.candidates, args.exclusions, args.source_summary, args.output), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
