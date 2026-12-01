from __future__ import annotations

import hashlib
import json
from pathlib import Path

from src.evaluation import build_evaluation_report
from src.evaluation.readiness import _unlock_validated_metric_gates


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest_record() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "sample_id": "case_001",
        "case_path": "cases/case_001/case.json",
        "source_type": "self_created_fully_synthetic_pair",
        "source_url_or_generation_source": "unit_test",
        "license_or_permission": "team_owned",
        "original_asset_sha256": ["a" * 64],
        "content_type": ["post", "image"],
        "ground_truth_label": "manipulated",
        "forgery_type": ["fixture_edit"],
        "forgery_steps": ["fixture step"],
        "text_spans": [],
        "image_mask_paths": ["cases/case_001/annotations/mask.png"],
        "comment_cluster_labels": {},
        "generator_or_editor": "unit_test",
        "group_id": "source_001",
        "split": "validation",
        "data_version": "smoke_v1",
    }


def _write_dataset(tmp_path: Path) -> Path:
    manifest = tmp_path / "dataset_manifest.jsonl"
    manifest.write_text(json.dumps(_manifest_record()) + "\n", encoding="utf-8")
    annotation_dir = tmp_path / "cases" / "case_001" / "annotations"
    annotation_dir.mkdir(parents=True)
    case = {
        "schema_version": "1.0",
        "case_id": "case_001",
        "source_type": "fixture",
        "post": {
            "content": "测试内容",
            "images": [
                {
                    "image_id": "img_after",
                    "path": "images/after.png",
                    "role": "after",
                    "sha256": "a" * 64,
                }
            ],
        },
        "comments": [],
        "metadata": {
            "platform": "synthetic",
            "product_name": None,
            "ingested_at": "2026-09-11T00:00:00Z",
        },
    }
    (annotation_dir.parent / "case.json").write_text(
        json.dumps(case, ensure_ascii=False), encoding="utf-8"
    )
    (annotation_dir / "mask.png").write_bytes(b"mask")
    metadata = {
        "annotation_type": "weak_polygon_v1",
        "review_status": "pending_member_a_independent_review",
        "not_suitable_for": ["pixel_iou", "pixel_f1"],
    }
    (annotation_dir / "mask.meta.json").write_text(
        json.dumps(metadata), encoding="utf-8"
    )
    return manifest


def _write_snapshot(tmp_path: Path, *, artifact_hash: str) -> Path:
    snapshot = {
        "case_id": "case_001",
        "run": {
            "schema_version": "1.0",
            "run_id": "run_001",
            "case_id": "case_001",
            "status": "completed",
            "runtime_profile": "local_fallback",
            "created_at": "2026-09-11T00:00:00Z",
            "started_at": "2026-09-11T00:00:01Z",
            "finished_at": "2026-09-11T00:00:02Z",
            "duration_ms": 1000,
            "modules": [
                {
                    "module_name": "fixture",
                    "status": "completed",
                    "started_at": "2026-09-11T00:00:01Z",
                    "finished_at": "2026-09-11T00:00:02Z",
                    "duration_ms": 1000,
                    "retry_count": 0,
                    "timeout_ms": 2000,
                    "model_profile": "fixture_v1",
                    "failure_code": None,
                    "fallback_used": False,
                    "is_precomputed": False,
                    "output_evidence_ids": ["ev_001"],
                }
            ],
            "report_id": "report_001",
            "failure_code": None,
        },
        "evidence": [
            {
                "schema_version": "1.1",
                "evidence_id": "ev_001",
                "case_id": "case_001",
                "run_id": "run_001",
                "dimension": "image_forensics",
                "finding": "fixture finding",
                "producer": {
                    "method": "fixture",
                    "model_name": "Fixture",
                    "model_revision": "fixture-v1",
                    "role": "test",
                    "preprocess_version": "fixture-v1",
                },
                "score": {
                    "raw_score": 0.8,
                    "calibrated_score": None,
                    "risk_score": 0.8,
                    "evidence_strength": "medium",
                    "input_quality": "acceptable",
                    "threshold_version": "fixture-v1",
                },
                "provenance": {
                    "input_sha256": "a" * 64,
                    "artifacts": [
                        {
                            "artifact_id": "raw",
                            "kind": "raw_output",
                            "path": "artifacts/raw.json",
                            "sha256": artifact_hash,
                            "media_type": "application/json",
                        }
                    ],
                    "source_refs": [],
                },
                "localization": {
                    "target_type": "image",
                    "target_id": "img_after",
                    "coordinate_space": "fixture_px",
                    "mask_artifact_id": None,
                    "text_span": None,
                    "comment_ids": [],
                    "transform_chain": [],
                },
                "relation": {"status": "supports", "claim_ids": []},
                "limitations": ["fixture only"],
                "created_at": "2026-09-11T00:00:02Z",
            }
        ],
        "report": {
            "schema_version": "1.0",
            "report_id": "report_001",
            "case_id": "case_001",
            "run_id": "run_001",
            "overall": {
                "verdict": "high_risk",
                "risk_score": 0.8,
                "evidence_sufficiency": "medium",
                "input_quality": "acceptable",
                "fusion_version": "fixture-v1",
            },
            "dimensions": [
                {
                    "dimension": "image_forensics",
                    "status": "completed",
                    "risk_score": 0.8,
                    "evidence_ids": ["ev_001"],
                    "summary": "fixture",
                    "limitations": [],
                },
                {
                    "dimension": "claim_verification",
                    "status": "unavailable",
                    "risk_score": None,
                    "evidence_ids": [],
                    "summary": "fixture",
                    "limitations": [],
                },
                {
                    "dimension": "review_forensics",
                    "status": "unavailable",
                    "risk_score": None,
                    "evidence_ids": [],
                    "summary": "fixture",
                    "limitations": [],
                },
                {
                    "dimension": "cross_modal",
                    "status": "unavailable",
                    "risk_score": None,
                    "evidence_ids": [],
                    "summary": "fixture",
                    "limitations": [],
                },
            ],
            "supporting_evidence_ids": ["ev_001"],
            "conflicting_evidence_ids": [],
            "missing_information": [],
            "recommendations": ["fixture recommendation"],
            "limitations": ["fixture only"],
            "duration_ms": 1000,
        },
    }
    path = tmp_path / "snapshot.json"
    path.write_text(json.dumps(snapshot), encoding="utf-8")
    return path


def test_reports_engineering_pass_and_blocks_unsupported_metrics(
    tmp_path: Path,
) -> None:
    manifest = _write_dataset(tmp_path)
    artifact = tmp_path / "artifacts" / "raw.json"
    artifact.parent.mkdir()
    artifact.write_text("{}", encoding="utf-8")
    snapshot = _write_snapshot(tmp_path, artifact_hash=_sha256(artifact))

    report = build_evaluation_report(
        manifest_path=manifest,
        dataset_root=tmp_path,
        snapshot_paths=(snapshot,),
        artifact_root=tmp_path,
    )

    assert report["engineering_reliability"]["status"] == "passed"
    assert report["dataset"]["weak_mask_count"] == 1
    assert report["dataset"]["pixel_gold_mask_count"] == 0
    assert (
        report["formal_metric_gates"]["case_classification_metrics"]["status"]
        == "blocked"
    )
    assert (
        report["formal_metric_gates"]["pixel_localization_metrics"]["status"]
        == "blocked"
    )
    assert report["reported_detection_accuracy"] is None
    assert report["reported_pixel_iou"] is None


def test_reports_artifact_hash_failure(tmp_path: Path) -> None:
    manifest = _write_dataset(tmp_path)
    artifact = tmp_path / "artifacts" / "raw.json"
    artifact.parent.mkdir()
    artifact.write_text("{}", encoding="utf-8")
    snapshot = _write_snapshot(tmp_path, artifact_hash="0" * 64)

    report = build_evaluation_report(
        manifest_path=manifest,
        dataset_root=tmp_path,
        snapshot_paths=(snapshot,),
        artifact_root=tmp_path,
    )

    assert report["engineering_reliability"]["status"] == "failed"
    integrity = report["pipeline_snapshots"][0]["artifact_integrity"]
    assert integrity["sha256_mismatch"] == ["artifacts/raw.json"]


def test_validated_ground_truth_unlocks_only_supported_metric_gates() -> None:
    gates: dict[str, object] = {
        name: {"status": "blocked"}
        for name in (
            "case_classification_metrics",
            "pixel_localization_metrics",
            "domain_generalization_claim",
            "claim_verification_accuracy",
            "comment_authenticity_accuracy",
        )
    }
    report = {
        "status": "passed",
        "formal_metric_inputs": {
            "gold_test_case_labels": {"normal": 2, "manipulated": 2},
            "test_pixel_gold_mask_count": 1,
            "test_claim_label_count": 3,
            "real_test_comment_cluster_count": 2,
        },
    }

    _unlock_validated_metric_gates(gates, report)

    assert gates["case_classification_metrics"]["status"] == "ready"
    assert gates["pixel_localization_metrics"]["status"] == "ready"
    assert gates["claim_verification_accuracy"]["status"] == "ready"
    assert gates["comment_authenticity_accuracy"]["status"] == "ready"
    assert gates["domain_generalization_claim"]["status"] == "blocked"
