from __future__ import annotations

from typing import Any

import pytest


@pytest.fixture
def valid_case_data() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "case_id": "sample_0001",
        "source_type": "dataset_folder",
        "post": {
            "content": "连续使用7天，细纹全部消失……",
            "images": [
                {
                    "image_id": "img_01",
                    "path": "post/image_1.jpg",
                    "role": "before",
                    "sha256": "a" * 64,
                },
                {
                    "image_id": "img_02",
                    "path": "post/image_2.jpg",
                    "role": "after",
                    "sha256": "b" * 64,
                },
            ],
        },
        "comments": [
            {
                "comment_id": "c001",
                "text": "真的太好用了！",
                "timestamp": "2026-07-01T10:03:00+08:00",
                "rating": 5,
                "account_id_hash": f"sha256:{'c' * 64}",
            }
        ],
        "metadata": {
            "platform": "synthetic",
            "product_name": None,
            "ingested_at": "2026-08-04T12:00:00+08:00",
        },
    }


@pytest.fixture
def valid_evidence_data() -> dict[str, Any]:
    return {
        "schema_version": "1.1",
        "evidence_id": "EV_IMG_003",
        "case_id": "sample_0001",
        "run_id": "run_20260804_001",
        "dimension": "image_manipulation",
        "finding": "面颊区域纹理连续性异常",
        "producer": {
            "method": "iml_vit_adapter_v1",
            "model_name": "IML-ViT",
            "model_revision": "locked_revision",
            "role": "production_baseline",
            "preprocess_version": "image_pipeline_v1",
        },
        "score": {
            "raw_score": 0.82,
            "calibrated_score": None,
            "risk_score": 0.74,
            "evidence_strength": "medium",
            "input_quality": "degraded",
            "threshold_version": "thresholds_v1",
        },
        "provenance": {
            "input_sha256": "b" * 64,
            "artifacts": [
                {
                    "artifact_id": "art_mask",
                    "kind": "mask",
                    "path": "artifacts/EV_IMG_003/mask.png",
                    "sha256": "d" * 64,
                    "media_type": "image/png",
                },
                {
                    "artifact_id": "art_raw_output",
                    "kind": "raw_output",
                    "path": "artifacts/EV_IMG_003/raw_output.json",
                    "sha256": "e" * 64,
                    "media_type": "application/json",
                },
            ],
            "source_refs": [],
        },
        "localization": {
            "target_type": "image",
            "target_id": "img_02",
            "coordinate_space": "original_image_px",
            "mask_artifact_id": "art_mask",
            "text_span": None,
            "comment_ids": [],
            "transform_chain": [
                {
                    "operation": "resize",
                    "size": {"width": 512, "height": 512},
                    "interpolation": "bilinear",
                    "keep_aspect_ratio": False,
                    "antialias": True,
                }
            ],
        },
        "relation": {"status": "supports", "claim_ids": ["claim_01"]},
        "limitations": ["输入为二次 JPEG 压缩图"],
        "created_at": "2026-08-04T12:00:30+08:00",
    }


@pytest.fixture
def valid_report_data() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "report_id": "report_001",
        "case_id": "sample_0001",
        "run_id": "run_20260804_001",
        "overall": {
            "verdict": "medium_risk",
            "risk_score": 0.62,
            "evidence_sufficiency": "medium",
            "input_quality": "degraded",
            "fusion_version": "fusion_rules_v1",
        },
        "dimensions": [
            {
                "dimension": "claim_verification",
                "status": "unavailable",
                "risk_score": None,
                "evidence_ids": [],
                "summary": "宣称核验模块未产生可用结果",
                "limitations": ["当前运行未加载权威资料快照"],
            },
            {
                "dimension": "image_forensics",
                "status": "completed",
                "risk_score": 0.74,
                "evidence_ids": ["EV_IMG_003"],
                "summary": "图像取证发现面颊区域纹理连续性异常",
                "limitations": ["输入为二次 JPEG 压缩图"],
            },
            {
                "dimension": "review_forensics",
                "status": "insufficient",
                "risk_score": None,
                "evidence_ids": [],
                "summary": "评论字段不足，无法可靠计算风险分",
                "limitations": ["缺少评论账号历史"],
            },
            {
                "dimension": "cross_modal",
                "status": "unavailable",
                "risk_score": None,
                "evidence_ids": [],
                "summary": "跨模态模块未产生可用结果",
                "limitations": ["缺少可比较的跨模态结果"],
            },
        ],
        "supporting_evidence_ids": ["EV_IMG_003"],
        "conflicting_evidence_ids": [],
        "missing_information": ["评论账号历史"],
        "recommendations": [],
        "limitations": [],
        "duration_ms": 12640,
    }


@pytest.fixture
def valid_run_data() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "run_id": "run_20260804_001",
        "case_id": "sample_0001",
        "status": "analyzing",
        "runtime_profile": "local_fixture",
        "created_at": "2026-08-04T12:00:00+08:00",
        "started_at": "2026-08-04T12:00:01+08:00",
        "finished_at": None,
        "duration_ms": None,
        "modules": [
            {
                "module_name": "image_manipulation",
                "status": "completed",
                "started_at": "2026-08-04T12:00:10+08:00",
                "finished_at": "2026-08-04T12:00:22+08:00",
                "duration_ms": 12000,
                "retry_count": 0,
                "timeout_ms": 60000,
                "model_profile": "standard_v1",
                "failure_code": None,
                "fallback_used": False,
                "is_precomputed": False,
                "output_evidence_ids": ["EV_IMG_003"],
            }
        ],
        "report_id": None,
        "failure_code": None,
    }


@pytest.fixture
def valid_manifest_data() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "sample_id": "sample_0001",
        "case_path": "processed/sample_0001/case.json",
        "source_type": "self_created",
        "source_url_or_generation_source": "team deterministic edit pipeline",
        "license_or_permission": "team_owned",
        "original_asset_sha256": ["a" * 64],
        "content_type": ["post", "image", "comments"],
        "ground_truth_label": "manipulated",
        "forgery_type": ["skin_smoothing", "claim_exaggeration"],
        "forgery_steps": ["局部磨皮并同步保存掩码", "将28天改写为7天"],
        "text_spans": [{"start": 4, "end": 6, "label": "time_claim"}],
        "image_mask_paths": ["ground_truth/img_02_mask.png"],
        "comment_cluster_labels": {"c001": "template_cluster_01"},
        "generator_or_editor": "opencv_pipeline_v1",
        "group_id": "source_asset_0007",
        "split": "validation",
        "data_version": "dataset_v1",
    }
