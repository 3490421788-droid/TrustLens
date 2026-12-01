"""Prepare an independently recheckable activation proposal; never activate production."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from scripts.private_dataset_snapshot import DatasetSnapshot
from scripts.private_face_consumption_gate import (
    APPROVAL_SHA256,
    PURPOSE,
    load_approval,
)
from scripts.validate_private_face_dataset import expected_plan

REPO = Path(__file__).resolve().parents[1]
REQUEST_SHA256 = "48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928"
REVIEW_SHA = "a2a78b3fb3e4610da1d4e18b4604dc13b2bb324f"
VERSION = "face_restricted_release_candidate_2026-09-14_v1"


def proposed_registry(payload: bytes) -> dict[str, Any]:
    if hashlib.sha256(payload).hexdigest() != REQUEST_SHA256:
        raise ValueError("ACTIVATION_REQUEST_NOT_A_APPROVED")
    request = json.loads(payload)
    plan = expected_plan()
    if (
        request["purpose"] != PURPOSE
        or request["data_version"] != VERSION
        or request["case_policies"] != plan["cases"]
        or request["case_count"] != 40
        or request["image_count"] != 96
        or request["person_group_count"] != 31
        or len(request["files"]) != 179
        or request["consumer_authorized"] is not False
        or request["formal_metric_eligible"] is not False
        or request["public_redistribution"] is not False
        or request["training_started"] is not False
    ):
        raise ValueError("ACTIVATION_APPROVED_SCOPE_CHANGED")
    ids = [row["case_id"] for row in request["case_policies"]]
    if len(ids) != 40 or len(set(ids)) != 40:
        raise ValueError("ACTIVATION_CASE_SET_CHANGED")
    return {
        "schema_version": "private_face_consumption_approval_v1",
        "status": "APPROVED_RESTRICTED_CONSUMPTION",
        "purpose": PURPOSE,
        "data_version": VERSION,
        "request_sha256": REQUEST_SHA256,
        "case_ids": ids,
        "review_sha": REVIEW_SHA,
        "consumer_authorized": True,
        "formal_metric_eligible": False,
        "public_redistribution": False,
    }


def prepare(request_path: Path, output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError("ACTIVATION_OUTPUT_ALREADY_EXISTS")
    if output.resolve().is_relative_to(REPO):
        raise ValueError("ACTIVATION_CASE_IDS_MUST_REMAIN_PRIVATE")
    before = load_approval()
    if (
        before["status"] != "PENDING_INDEPENDENT_ADMISSION_REVIEW"
        or before["consumer_authorized"] is not False
    ):
        raise PermissionError("ACTIVATION_PRODUCTION_MUST_REMAIN_PENDING")
    registry = proposed_registry(request_path.read_bytes())
    encoded = (json.dumps(registry, ensure_ascii=False, indent=2) + "\n").encode(
        "utf-8"
    )
    receipt = {
        "schema_version": "private_face_activation_proposal_v1",
        "status": "PENDING_ACTIVATION_RECHECK",
        "production_registry_changed": False,
        "production_registry_sha256": APPROVAL_SHA256,
        "proposed_registry_sha256": hashlib.sha256(encoded).hexdigest(),
        "proposed_registry_size_bytes": len(encoded),
        "request_sha256": REQUEST_SHA256,
        "review_sha": REVIEW_SHA,
        "purpose": PURPOSE,
        "case_count": 40,
        "image_count": 96,
        "person_group_count": 31,
        "actual_consumption_performed": False,
        "training_started": False,
        "formal_new_cases": 0,
        "formal_metric_eligible": False,
        "public_redistribution": False,
    }
    output.mkdir(parents=True, exist_ok=False)
    with (output / "proposed_registry.json").open("xb") as stream:
        stream.write(encoded)
    if (output / "proposed_registry.json").read_bytes() != encoded:
        raise ValueError("ACTIVATION_PROPOSED_BYTES_CHANGED")
    if load_approval() != before:
        raise PermissionError("ACTIVATION_PRODUCTION_CHANGED")
    receipt_payload = (json.dumps(receipt, indent=2) + "\n").encode("utf-8")
    with (output / "activation_receipt.json").open(
        "x", encoding="utf-8", newline="\n"
    ) as stream:
        stream.write(json.dumps(receipt, indent=2) + "\n")
    final = DatasetSnapshot.capture(output)
    final.require_exact({"proposed_registry.json", "activation_receipt.json"})
    if (
        final.read("proposed_registry.json") != encoded
        or final.read("activation_receipt.json") != receipt_payload
    ):
        raise ValueError("ACTIVATION_PROPOSAL_CHANGED_BEFORE_SUCCESS")
    if load_approval() != before:
        raise PermissionError("ACTIVATION_PRODUCTION_CHANGED")
    final.assert_unchanged()
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.request, args.output)))


if __name__ == "__main__":
    main()
