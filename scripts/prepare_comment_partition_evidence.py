"""Bind a private raw snapshot to candidate/exclusion IDs without exporting text."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalized(value: str) -> str:
    value = re.sub(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", unicodedata.normalize("NFKC", value)
    )
    return re.sub(r"\s+", " ", value).strip()


def business_url(value: str) -> str | None:
    parts = urlsplit(value)
    if parts.scheme != "https" or parts.username or parts.password:
        return None
    host = parts.netloc.lower()
    if host in {"detail.tmall.com", "item.taobao.com"}:
        ids = [v for k, v in parse_qsl(parts.query) if k == "id"]
        if len(ids) != 1 or not ids[0].isdigit():
            return None
        return urlunsplit(("https", host, parts.path, urlencode({"id": ids[0]}), ""))
    if host == "item.jd.com" and re.fullmatch(r"/\d+\.html", parts.path):
        return urlunsplit(("https", host, parts.path, "", ""))
    return None


def rows(data: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")))


def prepare(
    raw_path: Path,
    candidates_path: Path,
    exclusions_path: Path,
    summary_path: Path,
    output: Path,
) -> dict[str, object]:
    if output.exists():
        raise FileExistsError("OUTPUT_EXISTS")
    repository = Path(__file__).resolve().parents[1]
    if output.resolve().is_relative_to(repository) or output.resolve() in {
        path.resolve() for path in (raw_path, candidates_path, exclusions_path, summary_path)
    }:
        raise ValueError("OUTPUT_MUST_BE_PRIVATE_AND_DISJOINT")
    payloads = [p.read_bytes() for p in (raw_path, candidates_path, exclusions_path)]
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    expected = [
        summary["input_snapshot_sha256"],
        summary["outputs"]["candidates"]["sha256"],
        summary["outputs"]["exclusions"]["sha256"],
    ]
    if [digest(data) for data in payloads] != expected:
        raise ValueError("SOURCE_SNAPSHOT_HASH_MISMATCH")
    raw, candidates, exclusions = [rows(data) for data in payloads]
    indexed = [
        {row["comment_id"]: row for row in collection}
        for collection in (raw, candidates, exclusions)
    ]
    if any(
        len(mapping) != len(collection)
        for mapping, collection in zip(
            indexed, (raw, candidates, exclusions), strict=True
        )
    ):
        raise ValueError("ID_DUPLICATE")
    raw_by_id, candidate_by_id, excluded_by_id = indexed
    if set(candidate_by_id) & set(excluded_by_id) or set(raw_by_id) != set(
        candidate_by_id
    ) | set(excluded_by_id):
        raise ValueError("RAW_PARTITION_NOT_EXACT")
    evidence = []
    temporal_excluded = []
    purchase_excluded = []
    urls: dict[str, set[str]] = {}
    for identifier, row in raw_by_id.items():
        text = normalized(row["text"])
        if identifier in candidate_by_id:
            candidate = candidate_by_id[identifier]
            if (
                text != candidate["text"]
                or row["product_id"] != candidate["product_id"]
            ):
                raise ValueError("CANDIDATE_RAW_CONTENT_MISMATCH")
            url = business_url(row["source_url"])
            urls.setdefault(row["product_id"], set())
            if url:
                urls[row["product_id"]].add(url)
            if not candidate["review_time"].strip():
                temporal_excluded.append(identifier)
            if not candidate["purchase_status"].strip():
                purchase_excluded.append(identifier)
        elif (
            digest(text.encode())
            != excluded_by_id[identifier]["normalized_text_sha256"]
        ):
            raise ValueError("EXCLUSION_RAW_HASH_MISMATCH")
        evidence.append(
            {
                "comment_id": identifier,
                "raw_row_sha256": digest(
                    json.dumps(row, ensure_ascii=False, sort_keys=True).encode()
                ),
                "normalized_text_sha256": digest(text.encode()),
                "disposition": "candidate"
                if identifier in candidate_by_id
                else "excluded",
            }
        )
    report = {
        "schema_version": "comment_raw_partition_v1",
        "source_hashes": expected,
        "raw_count": len(raw),
        "candidate_count": len(candidates),
        "excluded_count": len(exclusions),
        "partition_exact": True,
        "formal_admission": False,
        "rows": evidence,
        "product_business_urls": {key: sorted(value) for key, value in urls.items()},
        "missing_field_policy": {
            "missing_values": "null/not_collected; no imputation or truth inference",
            "temporal_analysis_excluded_ids": temporal_excluded,
            "purchase_analysis_excluded_ids": purchase_excluded,
            "analysis_permission_required": True,
            "labeling_allowed": False,
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write((json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode())
    return {
        "raw_count": len(raw),
        "candidate_count": len(candidates),
        "excluded_count": len(exclusions),
        "partition_exact": True,
        "missing_time_count": len(temporal_excluded),
        "missing_purchase_count": len(purchase_excluded),
        "product_url_recovered_count": sum(len(value) == 1 for value in urls.values()),
        "output": str(output),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("raw", "candidates", "exclusions", "summary", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.raw, args.candidates, args.exclusions, args.summary, args.output
            )
        )
    )


if __name__ == "__main__":
    main()
