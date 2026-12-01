from __future__ import annotations

import json
from pathlib import Path

from src.evaluation import validate_ground_truth_dataset


def _write_jsonl(path: Path, record: dict[str, object]) -> None:
    path.write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")


def _build_fixture(tmp_path: Path) -> tuple[Path, Path]:
    case_dir = tmp_path / "cases" / "normal_001"
    case_dir.mkdir(parents=True)
    _write_jsonl(
        tmp_path / "manifest.jsonl",
        {
            "schema_version": "1.0",
            "sample_id": "normal_001",
            "case_path": "cases/normal_001/case.json",
            "source_type": "licensed_real_image",
            "source_url_or_generation_source": "private",
            "license_or_permission": "team_authorized",
            "original_asset_sha256": ["a" * 64],
            "content_type": ["post", "image"],
            "ground_truth_label": "normal",
            "forgery_type": [],
            "forgery_steps": [],
            "text_spans": [],
            "image_mask_paths": [],
            "comment_cluster_labels": {},
            "generator_or_editor": "none",
            "group_id": "source_001",
            "split": "test",
            "data_version": "formal_v1",
        },
    )
    (case_dir / "case.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "case_id": "normal_001",
                "source_type": "licensed_real_image",
                "post": {
                    "content": "普通美妆内容",
                    "images": [
                        {
                            "image_id": "img_001",
                            "path": "images/image.png",
                            "role": "post",
                            "sha256": "a" * 64,
                        }
                    ],
                },
                "comments": [],
                "metadata": {
                    "platform": "authorized",
                    "product_name": None,
                    "ingested_at": "2026-09-11T12:00:00+08:00",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    ground_truth_path = tmp_path / "ground_truth.jsonl"
    _write_jsonl(
        ground_truth_path,
        {
            "schema_version": "1.0",
            "sample_id": "normal_001",
            "dataset_version": "formal_v1",
            "source_domain": "real",
            "case_label": "normal",
            "case_label_quality": "gold",
            "review": {
                "status": "approved",
                "created_by_role": "member_b",
                "reviewed_by_roles": ["member_a"],
                "approved_at": "2026-09-11T12:00:00+08:00",
            },
            "masks": [],
            "claims": [],
            "comment_clusters": [],
            "limitations": ["fixture"],
        },
    )
    return tmp_path / "manifest.jsonl", ground_truth_path


def test_valid_approved_ground_truth_reports_formal_inputs(tmp_path: Path) -> None:
    manifest_path, ground_truth_path = _build_fixture(tmp_path)

    report = validate_ground_truth_dataset(
        ground_truth_path=ground_truth_path,
        manifest_path=manifest_path,
        dataset_root=tmp_path,
    )

    assert report["status"] == "passed"
    assert report["approved_annotation_count"] == 1
    assert report["formal_metric_inputs"]["gold_case_labels"] == {"normal": 1}


def test_unknown_annotation_sample_fails_without_counting_approval(
    tmp_path: Path,
) -> None:
    manifest_path, ground_truth_path = _build_fixture(tmp_path)
    payload = json.loads(ground_truth_path.read_text(encoding="utf-8"))
    payload["sample_id"] = "unknown_001"
    _write_jsonl(ground_truth_path, payload)

    report = validate_ground_truth_dataset(
        ground_truth_path=ground_truth_path,
        manifest_path=manifest_path,
        dataset_root=tmp_path,
    )

    assert report["status"] == "failed"
    assert report["approved_annotation_count"] == 0
    assert report["errors"] == ["unknown_001: absent from dataset manifest"]
