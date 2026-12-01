"""Materialize a versioned private release candidate from A-approved snapshot bytes.

This tool is not a training/evaluation admission decision. A candidate remains
pending independent tool review; consumers must never trust mutable paths merely
because an earlier preparation succeeded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from scripts.private_dataset_snapshot import DatasetSnapshot
from scripts.validate_private_face_dataset import expected_plan, inspect_with_snapshot

REPO = Path(__file__).resolve().parents[1]
CONTRACT_REVIEW_SHA = "8a4c4f07c36b008f09974f0cb263414c8439fbe9"
CONTRACT_PRODUCT_SHA = "9595f9e22718a2eaa17cc4a4611ffb458523bb7b"


def write_payload(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(payload)
    if path.read_bytes() != payload:
        raise ValueError("RELEASE_COPY_BYTES_CHANGED")


def make_receipt(
    checked: dict[str, Any], source: DatasetSnapshot, version: str
) -> dict[str, Any]:
    return {
        "schema_version": "private_face_release_candidate_v1",
        "data_version": version,
        "status": "private_release_candidate_pending_tool_review",
        "contract_review_sha": CONTRACT_REVIEW_SHA,
        "contract_product_sha": CONTRACT_PRODUCT_SHA,
        "contract_review_scope": "validator_only_not_new_release_tool_approval",
        "case_count": checked["case_count"],
        "image_count": checked["image_count"],
        "person_group_count": checked["person_group_count"],
        "label": "indeterminate",
        "label_strength": "weak",
        "split": "train",
        "requires_governance_sidecar": True,
        "formal_new_cases": 0,
        "formal_metric_eligible": False,
        "training_started": False,
        "consumer_authorized": False,
        "files": {
            f"dataset/{name}": {
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
            for name, payload in sorted(source.payloads.items())
        },
    }


def receipt_bytes(receipt: dict[str, Any]) -> bytes:
    return (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def verify(output: Path, version: str) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", version):
        raise ValueError("RELEASE_VERSION_UNSAFE")
    checked, data = inspect_with_snapshot(output / "dataset", expected_plan())
    expected = make_receipt(checked, data, version)
    wrapper = DatasetSnapshot.capture(output)
    wrapper.require_exact(set(expected["files"]) | {"candidate_receipt.json"})
    if wrapper.read("candidate_receipt.json") != receipt_bytes(expected):
        raise ValueError("RELEASE_FINAL_RECEIPT_CHANGED")
    for name, payload in data.payloads.items():
        if wrapper.read(f"dataset/{name}") != payload:
            raise ValueError("RELEASE_FINAL_MEMBER_CHANGED")
    data.assert_unchanged()
    wrapper.assert_unchanged()
    return expected


def prepare(root: Path, output: Path, version: str) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", version):
        raise ValueError("RELEASE_VERSION_UNSAFE")
    if output.exists():
        raise FileExistsError("RELEASE_OUTPUT_ALREADY_EXISTS")
    source_path, output_path = root.resolve(), output.resolve()
    if (
        output_path.is_relative_to(REPO)
        or source_path.is_relative_to(output_path)
        or output_path.is_relative_to(source_path)
    ):
        raise ValueError("RELEASE_PATH_NOT_PRIVATE_OR_OVERLAPPING")
    checked, source = inspect_with_snapshot(root, expected_plan())
    output.mkdir(parents=True, exist_ok=False)
    data_root = output / "dataset"
    for name, payload in source.payloads.items():
        write_payload(data_root / name, payload)
    copied_report, copied = inspect_with_snapshot(data_root, expected_plan())
    if checked != copied_report or dict(source.payloads) != dict(copied.payloads):
        raise ValueError("RELEASE_SNAPSHOT_DIFFERS")
    source.assert_unchanged()
    copied.assert_unchanged()
    receipt = make_receipt(checked, source, version)
    # Write completion evidence only after both source and copied data pass.
    receipt_payload = receipt_bytes(receipt)
    write_payload(output / "candidate_receipt.json", receipt_payload)
    completed = DatasetSnapshot.capture(output)
    completed.require_exact(set(receipt["files"]) | {"candidate_receipt.json"})
    if completed.read("candidate_receipt.json") != receipt_payload:
        raise ValueError("RELEASE_FINAL_RECEIPT_CHANGED")
    for name, value in receipt["files"].items():
        payload = completed.read(name)
        if (
            len(payload) != value["size_bytes"]
            or hashlib.sha256(payload).hexdigest() != value["sha256"]
        ):
            raise ValueError("RELEASE_FINAL_MEMBER_CHANGED")
    source.assert_unchanged()
    copied.assert_unchanged()
    completed.assert_unchanged()
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if args.verify_only:
        if args.output is not None:
            parser.error("--output must not be used with --verify-only")
        receipt = verify(args.root, args.version)
    else:
        if args.output is None:
            parser.error("--output is required for preparation")
        receipt = prepare(args.root, args.output, args.version)
    print(json.dumps({key: value for key, value in receipt.items() if key != "files"}))


if __name__ == "__main__":
    main()
