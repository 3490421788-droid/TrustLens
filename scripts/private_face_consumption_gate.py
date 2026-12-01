"""Default-deny, purpose-scoped private face consumption from owned bytes only."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any

from scripts.face_dataset_anchors import canonical_case
from scripts.prepare_private_face_release import make_receipt, receipt_bytes
from scripts.private_dataset_snapshot import DatasetSnapshot
from scripts.validate_private_face_dataset import expected_plan, inspect_with_snapshot

REPO = Path(__file__).resolve().parents[1]
APPROVAL_PATH = REPO / "configs/data/private_face_consumption_approval_v1.json"
APPROVAL_SHA256 = "e03d917bd610c4333123850d83727d62ab12aa93b7ebdb6d00410593636732a5"
PURPOSE = "internal_unlabeled_preparation"


def load_approval() -> dict[str, Any]:
    payload = APPROVAL_PATH.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(payload).hexdigest() != APPROVAL_SHA256:
        raise PermissionError("ADMISSION_APPROVAL_NOT_FROZEN")
    return json.loads(payload)


def request_bytes(request: dict[str, Any]) -> bytes:
    return (json.dumps(request, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def build_request(
    root: Path, version: str
) -> tuple[dict[str, Any], Mapping[str, bytes]]:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", version):
        raise ValueError("RELEASE_VERSION_UNSAFE")
    plan = expected_plan()
    checked, data = inspect_with_snapshot(root / "dataset", plan)
    receipt = make_receipt(checked, data, version)
    wrapper = DatasetSnapshot.capture(root)
    wrapper.require_exact(set(receipt["files"]) | {"candidate_receipt.json"})
    if wrapper.read("candidate_receipt.json") != receipt_bytes(receipt):
        raise ValueError("RELEASE_FINAL_RECEIPT_CHANGED")
    for name, payload in data.payloads.items():
        if wrapper.read(f"dataset/{name}") != payload:
            raise ValueError("RELEASE_FINAL_MEMBER_CHANGED")
    for row in plan["cases"]:
        allowed = set(row["allowed_uses"])
        if not allowed & {
            "internal_training_unlabeled",
            "internal_training_unlabeled_after_split_freeze",
        }:
            raise PermissionError("CASE_PURPOSE_NOT_ALLOWED")
        if (
            row["approved_split"] != "train"
            or row["approved_split_frozen"] is not True
            or row["formal_metric_eligible"] is not False
        ):
            raise PermissionError("CASE_GOVERNANCE_BOUNDARY_CHANGED")
    request = {
        "schema_version": "private_face_consumption_request_v1",
        "status": "PENDING_INDEPENDENT_ADMISSION_REVIEW",
        "purpose": PURPOSE,
        "data_version": version,
        "source_tool_review_sha": "639c1c5c94d58b3e527a848327659c2aaa244dd4",
        "candidate_receipt_sha256": hashlib.sha256(
            wrapper.read("candidate_receipt.json")
        ).hexdigest(),
        "case_count": checked["case_count"],
        "image_count": checked["image_count"],
        "person_group_count": checked["person_group_count"],
        "label": "indeterminate",
        "label_strength": "weak",
        "formal_new_cases": 0,
        "formal_metric_eligible": False,
        "training_started": False,
        "consumer_authorized": False,
        "public_redistribution": False,
        "case_policies": plan["cases"],
        "files": receipt["files"],
    }
    data.assert_unchanged()
    wrapper.assert_unchanged()
    return request, data.payloads


def consume(root: Path, case_id: str, purpose: str) -> Mapping[str, bytes]:
    """Return no mutable paths; production remains denied until independent approval."""
    if purpose != PURPOSE:
        raise PermissionError("CONSUMPTION_PURPOSE_DENIED")
    approval = load_approval()
    if (
        approval["status"] != "APPROVED_RESTRICTED_CONSUMPTION"
        or approval["consumer_authorized"] is not True
        or approval["purpose"] != PURPOSE
        or approval["formal_metric_eligible"] is not False
        or approval["public_redistribution"] is not False
        or not re.fullmatch(r"[0-9a-f]{40}", approval.get("review_sha") or "")
    ):
        raise PermissionError("INDEPENDENT_ADMISSION_REQUIRED")
    request, payloads = build_request(root, approval["data_version"])
    ids = [row["case_id"] for row in request["case_policies"]]
    if (
        approval["case_ids"] != ids
        or hashlib.sha256(request_bytes(request)).hexdigest()
        != approval["request_sha256"]
    ):
        raise PermissionError("ADMISSION_REQUEST_IDENTITY_CHANGED")
    if case_id not in ids:
        raise PermissionError("CASE_NOT_ADMITTED")
    case, _, _ = canonical_case(payloads[f"source_cases/{case_id}/case.json"])
    names = {f"cases/{case_id}/case.json", "governance.json"}
    names.update(f"cases/{case_id}/{image.path}" for image in case.post.images)
    return MappingProxyType({name: payloads[name] for name in sorted(names)})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--request-output", type=Path, required=True)
    args = parser.parse_args()
    destination = args.request_output.resolve()
    if destination.is_relative_to(REPO) or destination.is_relative_to(
        args.root.resolve()
    ):
        parser.error(
            "request must be stored outside Git and outside the candidate root"
        )
    request, _ = build_request(args.root, args.version)
    with args.request_output.open("xb") as stream:
        stream.write(request_bytes(request))
    print(
        json.dumps(
            {
                key: value
                for key, value in request.items()
                if key not in {"files", "case_policies"}
            }
        )
    )


if __name__ == "__main__":
    main()
