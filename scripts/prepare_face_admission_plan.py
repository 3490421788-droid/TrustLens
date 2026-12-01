"""Merge independent face decisions into a non-admitting split proposal."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any


def prepare(
    base: list[dict[str, str]], closure: list[dict[str, str]]
) -> dict[str, Any]:
    def keyed(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
        result = {row["case_id"]: row for row in rows}
        if len(result) != len(rows):
            raise ValueError("DUPLICATE_CASE")
        return result

    merged = keyed(base)
    updates = keyed(closure)
    if len(merged) != 40 or len(updates) != 5:
        raise ValueError("EXPECTED_40_BASE_AND_5_CLOSURE")
    for case_id, row in updates.items():
        if case_id not in merged:
            raise ValueError("CLOSURE_CASE_NOT_IN_BASE")
        if row["person_group"] != merged[case_id]["person_group"]:
            raise ValueError("PERSON_GROUP_CHANGED")
        merged[case_id] = row

    plans: list[dict[str, Any]] = []
    group_splits: dict[str, set[str]] = {}
    for case_id, row in sorted(merged.items()):
        if row["decision"] != "APPROVED_WITH_RESTRICTIONS":
            raise ValueError("CASE_NOT_APPROVED")
        if row["label"] != "indeterminate" or row["label_quality"] != "weak":
            raise ValueError("LABEL_BOUNDARY_CHANGED")
        timestamp = datetime.fromisoformat(row["reviewed_at"])
        if (
            timestamp.utcoffset() is None
            or row["reviewer_role"] != "member_a_independent"
        ):
            raise ValueError("REVIEW_PROVENANCE_INVALID")
        split = row["split"]
        if split and split != "train":
            raise ValueError("NON_TRAIN_SPLIT")
        group_splits.setdefault(row["person_group"], set()).add(split or "train")
        plans.append(
            {
                "case_id": case_id,
                "person_group": row["person_group"],
                "label": "indeterminate",
                "label_quality": "weak",
                "approved_split": split or None,
                "approved_split_frozen": row["split_frozen"].lower() == "true",
                "proposed_split": "train",
                "split_approval_pending": not split,
                "allowed_uses": row["allowed_uses"].split(";"),
                "forbidden_uses": row.get("forbidden_uses", "").split(";")
                if row.get("forbidden_uses")
                else [],
                "reviewer_role": row["reviewer_role"],
                "reviewed_at": row["reviewed_at"],
                "notes": row["notes"],
                "formal_admission": False,
                "formal_metric_eligible": False,
            }
        )
    if any(len(splits) != 1 for splits in group_splits.values()):
        raise ValueError("PERSON_GROUP_SPLIT_CONFLICT")
    return {
        "schema_version": "face_restricted_admission_plan_v1",
        "case_count": 40,
        "person_group_count": len(group_splits),
        "split_approval_pending_count": sum(p["split_approval_pending"] for p in plans),
        "formal_new_cases": 0,
        "cases": plans,
    }


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--closure", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(read_csv(args.base), read_csv(args.closure))
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key != "cases"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
