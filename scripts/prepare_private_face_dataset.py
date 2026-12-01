"""Assemble approved face assets with a restrictive governance sidecar, not admission."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from scripts.audit_face_admission_payload import audit
from scripts.freeze_face_admission_plan import REVIEW_SHA
from src.schemas import Case, DatasetManifest

EXTRA_METADATA = {"formal_admission", "remediation_version", "review_status"}


def build(plan: dict[str, Any], roots: list[Path], output: Path) -> dict[str, Any]:
    if output.exists():
        raise FileExistsError("OUTPUT_ALREADY_EXISTS")
    if (
        plan.get("independent_review_sha") != REVIEW_SHA
        or plan.get("split_approval_pending_count") != 0
    ):
        raise ValueError("PLAN_NOT_INDEPENDENTLY_FROZEN")
    if (
        len(plan["cases"]) != 40
        or len({r["person_group"] for r in plan["cases"]}) != 31
    ):
        raise ValueError("PLAN_COUNTS_CHANGED")
    for row in plan["cases"]:
        if (
            row["approved_split"] != "train"
            or row["approved_split_frozen"] is not True
            or row["split_approval_pending"] is not False
            or row["label"] != "indeterminate"
            or row["label_quality"] != "weak"
            or row["formal_metric_eligible"] is not False
            or row["formal_admission"] is not False
        ):
            raise ValueError("GOVERNANCE_BOUNDARY_CHANGED")
    checked = audit(plan, roots)
    if checked["release_blocker_count"]:
        raise ValueError("RELEASE_IMAGE_BLOCKED")
    indexed = {row["case_id"]: row for row in plan["cases"]}
    manifest_rows: list[dict[str, Any]] = []
    provenance: list[dict[str, Any]] = []
    for selected in checked["cases"]:
        case_id = selected["case_id"]
        source = Path(selected["selected_case_path"])
        source_bytes = source.read_bytes()
        raw = json.loads(source_bytes.decode("utf-8-sig"))
        canonical = copy.deepcopy(raw)
        extras = set(canonical["metadata"]) - {
            "platform",
            "product_name",
            "ingested_at",
        }
        if extras - EXTRA_METADATA:
            raise ValueError("UNKNOWN_METADATA_EXTENSION")
        moved = {key: canonical["metadata"].pop(key) for key in sorted(extras)}
        case = Case.model_validate(canonical)
        destination = output / "cases" / case_id
        destination.mkdir(parents=True)
        frozen_source = output / "source_cases" / case_id / "case.json"
        frozen_source.parent.mkdir(parents=True)
        with frozen_source.open("xb") as stream:
            stream.write(source_bytes)
        for ref in case.post.images:
            image_source = (source.parent / ref.path).resolve()
            if not image_source.is_relative_to(source.parent.resolve()):
                raise ValueError("UNSAFE_IMAGE_PATH")
            payload = image_source.read_bytes()
            if hashlib.sha256(payload).hexdigest() != ref.sha256:
                raise ValueError("IMAGE_CHANGED_BEFORE_COPY")
            target = destination / ref.path
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(payload)
            if image_source.read_bytes() != payload or target.read_bytes() != payload:
                raise ValueError("IMAGE_CHANGED_DURING_COPY")
        case_payload = case.model_dump_json(indent=2) + "\n"
        (destination / "case.json").write_text(
            case_payload, encoding="utf-8", newline="\n"
        )
        if source.read_bytes() != source_bytes:
            raise ValueError("CASE_CHANGED_DURING_COPY")
        row = indexed[case_id]
        manifest = DatasetManifest.model_validate(
            {
                "schema_version": "1.0",
                "sample_id": case_id,
                "case_path": f"cases/{case_id}/case.json",
                "source_type": case.source_type,
                "source_url_or_generation_source": f"private_volunteer_collection;A_review:{REVIEW_SHA}",
                "license_or_permission": "user_declared_permission_A_restricted_approval_not_platform_written_permission;governance.json_required",
                "original_asset_sha256": list(
                    dict.fromkeys(ref.sha256 for ref in case.post.images)
                ),
                "content_type": ["image", "text"],
                "ground_truth_label": "indeterminate",
                "forgery_type": [],
                "forgery_steps": [],
                "text_spans": [],
                "image_mask_paths": [],
                "comment_cluster_labels": {},
                "generator_or_editor": "original_edit_history_not_verified;see_governance",
                "group_id": row["person_group"],
                "split": "train",
                "data_version": "face_restricted_prepare_v1",
            }
        )
        manifest_rows.append(manifest.model_dump(mode="json"))
        provenance.append(
            {
                "case_id": case_id,
                "source_case_sha256": hashlib.sha256(source_bytes).hexdigest(),
                "prepared_case_sha256": hashlib.sha256(
                    case_payload.encode("utf-8")
                ).hexdigest(),
                "metadata_extensions_preserved": moved,
            }
        )
    governance = {
        "schema_version": "private_face_dataset_governance_v1",
        "status": "prepared_not_formally_admitted",
        "formal_new_cases": 0,
        "formal_metric_eligible": False,
        "requires_governance_sidecar": True,
        "asset_hash_field_note": "Manifest original_asset_sha256 enumerates active approved CaseImage bytes as required by existing validator; do not interpret privacy derivatives as original camera files.",
        "plan": plan,
        "case_provenance": provenance,
    }
    (output / "manifest.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in manifest_rows),
        encoding="utf-8",
        newline="\n",
    )
    (output / "governance.json").write_text(
        json.dumps(governance, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    receipt = {
        "status": "prepared_not_formally_admitted",
        "case_count": checked["case_count"],
        "image_count": checked["image_count"],
        "person_group_count": 31,
        "formal_new_cases": 0,
        "manifest_sha256": hashlib.sha256(
            (output / "manifest.jsonl").read_bytes()
        ).hexdigest(),
        "governance_sha256": hashlib.sha256(
            (output / "governance.json").read_bytes()
        ).hexdigest(),
    }
    (output / "receipt.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--case-root", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            build(
                json.loads(args.plan.read_text(encoding="utf-8")),
                args.case_root,
                args.output,
            )
        )
    )


if __name__ == "__main__":
    main()
