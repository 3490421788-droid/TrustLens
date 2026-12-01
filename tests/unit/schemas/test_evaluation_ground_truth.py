from __future__ import annotations

from copy import deepcopy

import pytest
from pydantic import ValidationError

from src.schemas import (
    Case,
    DatasetManifest,
    EvaluationGroundTruth,
    validate_evaluation_ground_truth_context,
)


def _annotation() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "sample_id": "sample_001",
        "dataset_version": "formal_v1",
        "source_domain": "real",
        "case_label": "manipulated",
        "case_label_quality": "gold",
        "review": {
            "status": "approved",
            "created_by_role": "member_b",
            "reviewed_by_roles": ["member_a"],
            "approved_at": "2026-09-11T12:00:00+08:00",
        },
        "masks": [
            {
                "target_image_id": "img_after",
                "mask_path": "cases/sample_001/annotations/gold.png",
                "mask_sha256": "a" * 64,
                "annotation_type": "pixel_gold_v1",
                "suitable_for": ["pixel_iou", "pixel_f1"],
                "limitations": ["边界按可见编辑区域标注"],
            }
        ],
        "claims": [
            {
                "claim_id": "claim_001",
                "target_id": "post.content",
                "span": {"start": 0, "end": 4},
                "verdict": "contradicted",
                "evidence_source_ids": ["source_001"],
                "rationale": "权威来源不支持该绝对化宣称",
            }
        ],
        "comment_clusters": [
            {
                "cluster_id": "cluster_001",
                "comment_ids": ["c001"],
                "verdict": "organic",
                "has_account_behavior_features": True,
                "label_basis": ["时间与账号行为经授权核验"],
            }
        ],
        "limitations": ["仅用于冻结测试集"],
    }


def _manifest() -> DatasetManifest:
    return DatasetManifest.model_validate(
        {
            "schema_version": "1.0",
            "sample_id": "sample_001",
            "case_path": "cases/sample_001/case.json",
            "source_type": "licensed_real_pair",
            "source_url_or_generation_source": "private_source",
            "license_or_permission": "team_authorized",
            "original_asset_sha256": ["b" * 64],
            "content_type": ["post", "image", "comments"],
            "ground_truth_label": "manipulated",
            "forgery_type": ["retouch"],
            "forgery_steps": ["localized edit"],
            "text_spans": [],
            "image_mask_paths": ["cases/sample_001/annotations/gold.png"],
            "comment_cluster_labels": {"c001": "organic"},
            "generator_or_editor": "private",
            "group_id": "source_001",
            "split": "test",
            "data_version": "formal_v1",
        }
    )


def _case() -> Case:
    return Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "sample_001",
            "source_type": "licensed_real_pair",
            "post": {
                "content": "七天见效测试文案",
                "images": [
                    {
                        "image_id": "img_after",
                        "path": "images/after.png",
                        "role": "after",
                        "sha256": "b" * 64,
                    }
                ],
            },
            "comments": [
                {
                    "comment_id": "c001",
                    "text": "测试评论",
                    "timestamp": None,
                    "rating": None,
                    "account_id_hash": None,
                }
            ],
            "metadata": {
                "platform": "authorized",
                "product_name": None,
                "ingested_at": "2026-09-11T12:00:00+08:00",
            },
        }
    )


def test_gold_annotation_round_trips_and_matches_context() -> None:
    annotation = EvaluationGroundTruth.model_validate(_annotation())

    validate_evaluation_ground_truth_context(annotation, _manifest(), _case())

    assert (
        EvaluationGroundTruth.model_validate_json(annotation.model_dump_json())
        == annotation
    )


def test_weak_polygon_cannot_claim_pixel_metrics() -> None:
    payload = deepcopy(_annotation())
    payload["masks"][0]["annotation_type"] = "weak_polygon_v1"

    with pytest.raises(ValidationError, match="weak polygon"):
        EvaluationGroundTruth.model_validate(payload)


def test_pixel_gold_requires_approved_independent_review() -> None:
    payload = deepcopy(_annotation())
    payload["review"]["status"] = "draft"
    payload["review"]["reviewed_by_roles"] = []
    payload["review"]["approved_at"] = None

    with pytest.raises(ValidationError, match="pixel gold"):
        EvaluationGroundTruth.model_validate(payload)


def test_creator_cannot_self_review() -> None:
    payload = deepcopy(_annotation())
    payload["review"]["reviewed_by_roles"] = ["member_b"]

    with pytest.raises(ValidationError, match="creator"):
        EvaluationGroundTruth.model_validate(payload)


def test_context_rejects_unknown_mask_target() -> None:
    payload = deepcopy(_annotation())
    payload["masks"][0]["target_image_id"] = "missing"
    annotation = EvaluationGroundTruth.model_validate(payload)

    with pytest.raises(ValueError, match="missing image"):
        validate_evaluation_ground_truth_context(annotation, _manifest(), _case())
