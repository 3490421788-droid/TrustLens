"""Validate a private prepared face dataset; success never authorizes formal metrics."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
from typing import Any

from PIL import Image

from scripts.face_dataset_anchors import canonical_case, load_anchor, manifest_for
from scripts.freeze_face_admission_plan import freeze
from scripts.prepare_face_admission_plan import prepare, read_csv
from scripts.private_dataset_snapshot import DatasetSnapshot
from src.demo.image_release import inspect_release_image
from src.schemas import DatasetManifest

REPO = Path(__file__).resolve().parents[1]


def expected_plan() -> dict[str, Any]:
    base = read_csv(
        REPO / "docs/reviews/a-formal-data-reaudit-2026-09-13/face-decisions.csv"
    )
    closure = read_csv(
        REPO / "docs/reviews/a-face-privacy-closure-2026-09-14/face-decisions.csv"
    )
    approvals = read_csv(
        REPO / "docs/reviews/a-face-admission-metadata-2026-09-14/split-decisions.csv"
    )
    return freeze(prepare(base, closure), approvals)


def inspect_with_snapshot(
    root: Path, approved_plan: dict[str, Any]
) -> tuple[dict[str, Any], DatasetSnapshot]:
    # CLI anchors come only from the frozen repository, never the inspected directory.
    anchors = load_anchor()
    if approved_plan != expected_plan():
        raise ValueError("CALLER_PLAN_NOT_INDEPENDENTLY_APPROVED")
    snapshot = DatasetSnapshot.capture(root)
    expected_files = {"receipt.json", "governance.json", "manifest.jsonl"}
    # Derive member paths from independently anchored source bytes, not the Manifest.
    for case_id in anchors["cases"]:
        source_name = f"source_cases/{case_id}/case.json"
        source_payload = snapshot.read(source_name)
        if (
            hashlib.sha256(source_payload).hexdigest()
            != anchors["cases"][case_id]["source_case_sha256"]
        ):
            raise ValueError("FROZEN_SOURCE_CASE_HASH_MISMATCH")
        source_case, _, _ = canonical_case(source_payload)
        if source_case.case_id != case_id:
            raise ValueError("FROZEN_CASE_ID_MISMATCH")
        expected_files.update({source_name, f"cases/{case_id}/case.json"})
        for image in source_case.post.images:
            name = f"cases/{case_id}/{image.path}"
            if name in expected_files:
                raise ValueError("DATASET_DUPLICATE_MEMBER")
            expected_files.add(name)
    snapshot.require_exact(expected_files)
    for name in ("receipt.json", "governance.json", "manifest.jsonl"):
        text_bytes = snapshot.read(name)
        if text_bytes.startswith(b"\xef\xbb\xbf") or b"\r" in text_bytes:
            raise ValueError("PREPARED_TEXT_NOT_UTF8_LF")
        try:
            text_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("PREPARED_TEXT_NOT_UTF8_LF") from exc
    receipt = json.loads(snapshot.read("receipt.json"))
    for name in ("manifest", "governance"):
        suffix = "jsonl" if name == "manifest" else "json"
        payload = snapshot.read(f"{name}.{suffix}")
        if hashlib.sha256(payload).hexdigest() != receipt[f"{name}_sha256"]:
            raise ValueError("PREPARED_RECEIPT_HASH_MISMATCH")
    governance = json.loads(snapshot.read("governance.json"))
    if (
        governance["status"] != "prepared_not_formally_admitted"
        or governance["formal_new_cases"] != 0
        or governance["formal_metric_eligible"] is not False
        or governance["requires_governance_sidecar"] is not True
    ):
        raise ValueError("GOVERNANCE_BOUNDARY_CHANGED")
    if governance["plan"] != approved_plan:
        raise ValueError("PLAN_DIFFERS_FROM_INDEPENDENT_DECISIONS")
    rows = [
        DatasetManifest.model_validate_json(line)
        for line in snapshot.read("manifest.jsonl").decode("utf-8").splitlines()
        if line.strip()
    ]
    indexed = {row["case_id"]: row for row in approved_plan["cases"]}
    if len(rows) != 40 or {row.sample_id for row in rows} != set(indexed):
        raise ValueError("MANIFEST_CASE_SET_CHANGED")
    for row in rows:
        if (
            row.ground_truth_label != "indeterminate"
            or row.split.value != "train"
            or row.group_id != indexed[row.sample_id]["person_group"]
            or row.case_path != f"cases/{row.sample_id}/case.json"
            or row.forgery_type
            or row.forgery_steps
            or row.image_mask_paths
            or row.text_spans
            or row.comment_cluster_labels
        ):
            raise ValueError("MANIFEST_BOUNDARY_CHANGED")
    provenance = governance["case_provenance"]
    if len(provenance) != 40 or {row["case_id"] for row in provenance} != set(indexed):
        raise ValueError("CASE_PROVENANCE_SET_CHANGED")
    image_count = 0
    for row in provenance:
        case_id = row["case_id"]
        frozen = anchors["cases"].get(case_id)
        if frozen is None:
            raise ValueError("CASE_NOT_IN_FROZEN_ANCHOR")
        source_payload = snapshot.read(f"source_cases/{case_id}/case.json")
        if (
            hashlib.sha256(source_payload).hexdigest() != frozen["source_case_sha256"]
            or row["source_case_sha256"] != frozen["source_case_sha256"]
        ):
            raise ValueError("FROZEN_SOURCE_CASE_HASH_MISMATCH")
        case, expected_bytes, moved = canonical_case(source_payload)
        payload = snapshot.read(f"cases/{case_id}/case.json")
        if payload.startswith(b"\xef\xbb\xbf") or b"\r" in payload:
            raise ValueError("CASE_NOT_UTF8_LF")
        if (
            payload != expected_bytes
            or hashlib.sha256(payload).hexdigest() != frozen["prepared_case_sha256"]
        ):
            raise ValueError("FROZEN_CANONICAL_CASE_MISMATCH")
        if row["metadata_extensions_preserved"] != moved:
            raise ValueError("METADATA_HISTORY_MISMATCH")
        if {image.image_id: image.sha256 for image in case.post.images} != frozen[
            "images"
        ]:
            raise ValueError("FROZEN_IMAGE_IDENTITY_MISMATCH")
        for image in case.post.images:
            image_payload = snapshot.read(f"cases/{case_id}/{image.path}")
            if (
                hashlib.sha256(image_payload).hexdigest()
                != frozen["images"][image.image_id]
            ):
                raise ValueError("FROZEN_IMAGE_HASH_MISMATCH")
            inspect_release_image(image_payload, Path(image.path).suffix)
            with Image.open(io.BytesIO(image_payload)) as decoded:
                decoded.load()
            image_count += 1
        actual_manifest = next(item for item in rows if item.sample_id == case_id)
        if actual_manifest.model_dump(mode="json") != manifest_for(
            case, indexed[case_id]["person_group"]
        ):
            raise ValueError("FROZEN_MANIFEST_FIELDS_MISMATCH")
        if hashlib.sha256(payload).hexdigest() != row["prepared_case_sha256"]:
            raise ValueError("PREPARED_CASE_HASH_MISMATCH")
    # Full frozen Manifest equality enforces no masks/spans/comment labels and train
    # grouping. Case schema, IDs, image hashes and decode above use ONLY owned bytes.
    if (
        receipt["case_count"] != len(rows)
        or receipt["image_count"] != image_count
        or receipt["person_group_count"] != 31
        or receipt["formal_new_cases"] != 0
        or receipt["status"] != "prepared_not_formally_admitted"
    ):
        raise ValueError("RECEIPT_COUNTS_OR_BOUNDARY_CHANGED")
    snapshot.assert_unchanged()
    return {
        "status": "private_preparation_gates_passed",
        "case_count": 40,
        "image_count": image_count,
        "person_group_count": 31,
        "standard_dataset_warnings": [],
        "validation_boundary": "owned_immutable_bytes_final_identity_checked",
        "formal_new_cases": 0,
        "formal_metric_eligible": False,
    }, snapshot


def inspect(root: Path, approved_plan: dict[str, Any]) -> dict[str, Any]:
    result, _ = inspect_with_snapshot(root, approved_plan)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(inspect(args.root.absolute(), expected_plan()), ensure_ascii=False)
    )


if __name__ == "__main__":
    main()
