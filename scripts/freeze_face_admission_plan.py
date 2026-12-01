"""Apply independent split approvals without admitting weak data or widening uses."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from scripts.prepare_face_admission_plan import read_csv

APPROVED_CASES = {
    f"case_candidate_real_{number}" for number in ("009", "013", "017", "020", "026")
}
REVIEW_SHA = "a197332d879672a1ed1c70b68fb669ec816c8d94"
APPROVAL_TEXT_SHA256 = (
    "35d6ccb6e47a6b1a4425504365d6c1ca75f419ccd1ab36b48a03d43df2075e82"
)


def freeze(plan: dict[str, Any], approvals: list[dict[str, str]]) -> dict[str, Any]:
    result = copy.deepcopy(plan)
    cases = {row["case_id"]: row for row in result["cases"]}
    decisions = {row["case_id"]: row for row in approvals}
    if len(cases) != 40 or len(result["cases"]) != 40:
        raise ValueError("EXPECTED_40_UNIQUE_CASES")
    if len(approvals) != 5 or set(decisions) != APPROVED_CASES:
        raise ValueError("EXPECTED_EXACT_FIVE_APPROVALS")
    if {
        key for key, row in cases.items() if row["split_approval_pending"]
    } != APPROVED_CASES:
        raise ValueError("PENDING_CASE_SET_CHANGED")
    for case_id, row in cases.items():
        if (
            row["label"] != "indeterminate"
            or row["label_quality"] != "weak"
            or row["formal_metric_eligible"]
            or row["formal_admission"]
        ):
            raise ValueError("LABEL_OR_ADMISSION_BOUNDARY_CHANGED")
        if case_id not in decisions:
            if (
                row["approved_split"] != "train"
                or row["approved_split_frozen"] is not True
            ):
                raise ValueError("EXISTING_SPLIT_NOT_FROZEN")
            continue
        decision = decisions[case_id]
        if decision["person_group"] != row["person_group"]:
            raise ValueError("PERSON_GROUP_CHANGED")
        if (
            decision["decision"] != "APPROVED_WITH_RESTRICTIONS"
            or decision["split"] != "train"
            or decision["split_frozen"] != "true"
            or decision["label"] != "indeterminate"
            or decision["label_strength"] != "weak"
            or decision["formal_metric_eligible"] != "false"
        ):
            raise ValueError("APPROVAL_BOUNDARY_CHANGED")
        reviewed = datetime.fromisoformat(decision["reviewed_at"])
        previous = datetime.fromisoformat(row["reviewed_at"])
        if (
            reviewed.utcoffset() is None
            or previous.utcoffset() is None
            or reviewed < previous
            or decision["reviewer_role"] != "member_a_independent"
        ):
            raise ValueError("REVIEW_PROVENANCE_INVALID")
        if not decision["usage_restrictions"].strip():
            raise ValueError("MISSING_RESTRICTIONS")
        row.update(
            approved_split="train",
            approved_split_frozen=True,
            split_approval_pending=False,
        )
        row["split_approval"] = {
            "review_sha": REVIEW_SHA,
            "reviewer_role": decision["reviewer_role"],
            "reviewed_at": decision["reviewed_at"],
            "usage_restrictions": decision["usage_restrictions"].split(";"),
        }
    if len({row["person_group"] for row in cases.values()}) != 31:
        raise ValueError("PERSON_GROUP_COUNT_CHANGED")
    result.update(
        schema_version="face_restricted_admission_plan_v2",
        split_approval_pending_count=0,
        train_split_frozen_count=40,
        formal_new_cases=0,
        independent_review_sha=REVIEW_SHA,
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--approvals", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    approval_text = args.approvals.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    if (
        hashlib.sha256(approval_text.encode("utf-8")).hexdigest()
        != APPROVAL_TEXT_SHA256
    ):
        raise ValueError("APPROVAL_FILE_NOT_FROZEN_A_REVIEW")
    result = freeze(
        json.loads(args.plan.read_text(encoding="utf-8")), read_csv(args.approvals)
    )
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({key: value for key, value in result.items() if key != "cases"}))


if __name__ == "__main__":
    main()
