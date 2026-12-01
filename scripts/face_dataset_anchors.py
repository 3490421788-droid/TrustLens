"""Independent repository anchors derived from the exact A-audited contract ZIP."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from scripts.freeze_face_admission_plan import REVIEW_SHA
from src.schemas import Case, DatasetManifest

ANCHOR_PATH = (
    Path(__file__).resolve().parents[1] / "configs/data/face_dataset_anchor_v1.json"
)


def canonical_case(payload: bytes) -> tuple[Case, bytes, dict[str, Any]]:
    raw = json.loads(payload.decode("utf-8-sig"))
    extras = set(raw["metadata"]) - {"platform", "product_name", "ingested_at"}
    if extras - {"formal_admission", "remediation_version", "review_status"}:
        raise ValueError("UNKNOWN_METADATA_EXTENSION")
    moved = {key: raw["metadata"].pop(key) for key in sorted(extras)}
    case = Case.model_validate(raw)
    return case, (case.model_dump_json(indent=2) + "\n").encode("utf-8"), moved


def manifest_for(case: Case, group_id: str) -> dict[str, Any]:
    return DatasetManifest.model_validate(
        {
            "schema_version": "1.0",
            "sample_id": case.case_id,
            "case_path": f"cases/{case.case_id}/case.json",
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
            "group_id": group_id,
            "split": "train",
            "data_version": "face_restricted_prepare_v1",
        }
    ).model_dump(mode="json")


def load_anchor() -> dict[str, Any]:
    anchor = json.loads(ANCHOR_PATH.read_text(encoding="utf-8"))
    digest = hashlib.sha256(
        json.dumps(anchor, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if digest != "13692dd0df2d8711148861240c22b6121efe0415b80d8c8ed523e15c8806a585":
        raise ValueError("REPOSITORY_ANCHOR_FINGERPRINT_MISMATCH")
    return anchor


def anchor_row(source: bytes) -> dict[str, Any]:
    case, prepared, _ = canonical_case(source)
    return {
        "source_case_sha256": hashlib.sha256(source).hexdigest(),
        "prepared_case_sha256": hashlib.sha256(prepared).hexdigest(),
        "images": {image.image_id: image.sha256 for image in case.post.images},
    }
