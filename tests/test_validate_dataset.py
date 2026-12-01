from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from PIL import Image

SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "validate_dataset.py"
SPEC = importlib.util.spec_from_file_location("validate_dataset", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


def create_complete_dataset(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    case_dir = tmp_path / "cases" / "sample_001"
    images_dir = case_dir / "images"
    annotations_dir = case_dir / "annotations"
    images_dir.mkdir(parents=True)
    annotations_dir.mkdir()
    before_path = images_dir / "before.png"
    after_path = images_dir / "after.png"
    mask_path = annotations_dir / "mask.png"
    Image.new("RGB", (4, 3), "white").save(before_path)
    Image.new("RGB", (4, 3), "gray").save(after_path)
    Image.new("L", (4, 3), 255).save(mask_path)
    case = {
        "schema_version": "1.0",
        "case_id": "sample_001",
        "source_type": "fixture",
        "post": {
            "content": "测试宣称",
            "images": [
                {
                    "image_id": "img_before",
                    "path": "images/before.png",
                    "role": "before",
                    "sha256": VALIDATOR.sha256_file(before_path),
                },
                {
                    "image_id": "img_after",
                    "path": "images/after.png",
                    "role": "after",
                    "sha256": VALIDATOR.sha256_file(after_path),
                },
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
            "platform": "synthetic",
            "product_name": None,
            "ingested_at": "2026-08-06T10:00:00+08:00",
        },
    }
    case_path = case_dir / "case.json"
    case_path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
    record = {
        "schema_version": "1.0",
        "sample_id": "sample_001",
        "case_path": "cases/sample_001/case.json",
        "source_type": "self_created",
        "source_url_or_generation_source": "unit_test",
        "license_or_permission": "team_owned",
        "original_asset_sha256": [
            VALIDATOR.sha256_file(before_path),
            VALIDATOR.sha256_file(after_path),
        ],
        "content_type": ["post", "image", "comments"],
        "ground_truth_label": "manipulated",
        "forgery_type": ["fixture_edit"],
        "forgery_steps": ["fixture step"],
        "text_spans": [{"start": 0, "end": 2, "label": "claim"}],
        "image_mask_paths": ["cases/sample_001/annotations/mask.png"],
        "comment_cluster_labels": {"c001": "fixture_cluster"},
        "generator_or_editor": "unit_test",
        "group_id": "source_001",
        "split": "test",
        "data_version": "test_v1",
    }
    manifest_path = tmp_path / "dataset_manifest.jsonl"
    manifest_path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    metadata = {
        "sample_id": "sample_001",
        "target_image_id": "img_after",
        "target_image_sha256": VALIDATOR.sha256_file(after_path),
        "mask_path": "annotations/mask.png",
        "mask_sha256": VALIDATOR.sha256_file(mask_path),
        "image_width": 4,
        "image_height": 3,
        "annotation_type": "global_comparison_mask_v1",
        "suitable_for": ["global_comparability_review", "adapter_smoke"],
        "not_suitable_for": [
            "qualitative_localization",
            "pixel_iou",
            "pixel_f1",
            "training_gold_mask",
        ],
    }
    mask_path.with_suffix(".meta.json").write_text(
        json.dumps(metadata), encoding="utf-8"
    )
    return manifest_path, case_path, after_path, mask_path


def test_rejects_unsafe_paths() -> None:
    assert VALIDATOR.is_safe_relative_path("pairs/a.png")
    assert not VALIDATOR.is_safe_relative_path("../secret.txt")
    assert not VALIDATOR.is_safe_relative_path("C:/secret.txt")


def test_detects_group_split_leakage(tmp_path: Path) -> None:
    manifest_path = tmp_path / "dataset_manifest.jsonl"
    base_record = {
        "schema_version": "1.0",
        "source_type": "self_created",
        "source_url_or_generation_source": "test",
        "license_or_permission": "team_owned",
        "original_asset_sha256": ["a" * 64],
        "content_type": ["post", "image"],
        "ground_truth_label": "normal",
        "forgery_type": [],
        "forgery_steps": [],
        "text_spans": [],
        "image_mask_paths": [],
        "comment_cluster_labels": {},
        "generator_or_editor": "unit_test",
        "group_id": "shared_source",
        "data_version": "test_v1",
    }
    (tmp_path / "processed" / "a").mkdir(parents=True)
    (tmp_path / "processed" / "b").mkdir(parents=True)
    (tmp_path / "processed" / "a" / "case.json").write_text("{}", encoding="utf-8")
    (tmp_path / "processed" / "b" / "case.json").write_text("{}", encoding="utf-8")
    records = [
        {
            **base_record,
            "sample_id": "a",
            "case_path": "processed/a/case.json",
            "split": "train",
        },
        {
            **base_record,
            "sample_id": "b",
            "case_path": "processed/b/case.json",
            "split": "test",
        },
    ]
    manifest_path.write_text(
        "\n".join(json.dumps(record) for record in records) + "\n",
        encoding="utf-8",
    )

    report = VALIDATOR.validate(tmp_path, manifest_path)

    assert report["status"] == "failed"
    assert any("leaks across splits" in error for error in report["errors"])


def test_complete_manifest_rejects_schema_extra_field(tmp_path: Path) -> None:
    case_path = tmp_path / "processed" / "sample_001" / "case.json"
    case_path.parent.mkdir(parents=True)
    case_path.write_text("{}", encoding="utf-8")
    record = {
        "schema_version": "1.0",
        "sample_id": "sample_001",
        "case_path": "processed/sample_001/case.json",
        "source_type": "self_created",
        "source_url_or_generation_source": "unit_test",
        "license_or_permission": "team_owned",
        "original_asset_sha256": ["a" * 64],
        "content_type": ["post", "image"],
        "ground_truth_label": "normal",
        "forgery_type": [],
        "forgery_steps": [],
        "text_spans": [],
        "image_mask_paths": [],
        "comment_cluster_labels": {},
        "generator_or_editor": "unit_test",
        "group_id": "source_001",
        "split": "test",
        "data_version": "test_v1",
        "unexpected": True,
    }
    manifest_path = tmp_path / "dataset_manifest.jsonl"
    manifest_path.write_text(json.dumps(record) + "\n", encoding="utf-8")

    report = VALIDATOR.validate(tmp_path, manifest_path)

    assert report["status"] == "failed"
    assert any("unexpected" in error for error in report["errors"])


def test_complete_case_validates_schema_hash_decode_and_mask_size(
    tmp_path: Path,
) -> None:
    manifest_path, _, _, _ = create_complete_dataset(tmp_path)

    report = VALIDATOR.validate(tmp_path, manifest_path)

    assert report["status"] == "passed"
    assert report["stats"]["schema_valid_case_count"] == 1
    assert report["stats"]["hash_and_decode_valid_image_count"] == 2
    assert report["stats"]["decode_valid_mask_count"] == 1


def test_complete_case_rejects_changed_image_bytes(tmp_path: Path) -> None:
    manifest_path, _, after_path, _ = create_complete_dataset(tmp_path)
    Image.new("RGB", (4, 3), "black").save(after_path)

    report = VALIDATOR.validate(tmp_path, manifest_path)

    assert report["status"] == "failed"
    assert any("INPUT_HASH_MISMATCH" in error for error in report["errors"])


def test_complete_case_rejects_mask_size_mismatch(tmp_path: Path) -> None:
    manifest_path, _, _, mask_path = create_complete_dataset(tmp_path)
    Image.new("L", (2, 2), 255).save(mask_path)

    report = VALIDATOR.validate(tmp_path, manifest_path)

    assert report["status"] == "failed"
    assert any("mask size" in error for error in report["errors"])


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("annotation_type", "weak_polygon_v1", "full mask requires"),
        ("suitable_for", ["qualitative_localization"], "enables forbidden uses"),
        ("suitable_for", ["pixel_iou"], "enables forbidden uses"),
        ("suitable_for", ["pixel_f1"], "enables forbidden uses"),
        ("suitable_for", ["training_gold_mask"], "enables forbidden uses"),
        (
            "not_suitable_for",
            ["pixel_iou", "pixel_f1", "training_gold_mask"],
            "must include",
        ),
        ("mask_sha256", "0" * 64, "mask_sha256 mismatch"),
        ("mask_path", "annotations/other.png", "mask_path mismatch"),
        ("sample_id", "other", "sample_id mismatch"),
        ("image_width", 5, "image_width mismatch"),
        ("image_height", 4, "image_height mismatch"),
        ("target_image_id", "unknown", "target_image_id is unknown"),
        ("target_image_sha256", "0" * 64, "target_image_sha256 mismatch"),
        ("suitable_for", "adapter_smoke", "must be a string list"),
        ("not_suitable_for", [None], "must be a string list"),
    ],
)
def test_rejects_mask_capability_or_identity_mismatch(
    tmp_path: Path, field: str, value: object, error: str
) -> None:
    manifest, _, _, mask = create_complete_dataset(tmp_path)
    path = mask.with_suffix(".meta.json")
    metadata = json.loads(path.read_text(encoding="utf-8"))
    metadata[field] = value
    path.write_text(json.dumps(metadata), encoding="utf-8")

    report = VALIDATOR.validate(tmp_path, manifest)

    assert report["status"] == "failed"
    assert any(error in message for message in report["errors"])


@pytest.mark.parametrize("content", [None, "{", "[]"])
def test_rejects_missing_or_malformed_mask_metadata(
    tmp_path: Path, content: str | None
) -> None:
    manifest, _, _, mask = create_complete_dataset(tmp_path)
    path = mask.with_suffix(".meta.json")
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    report = VALIDATOR.validate(tmp_path, manifest)
    assert report["status"] == "failed"
    assert any("annotation metadata" in error for error in report["errors"])


@pytest.mark.parametrize("promote_to_gold", [False, True])
def test_partial_weak_mask_allows_localization_but_never_gold(
    tmp_path: Path, promote_to_gold: bool
) -> None:
    manifest, _, _, mask = create_complete_dataset(tmp_path)
    with Image.open(mask) as image:
        image.putpixel((0, 0), 0)
        image.save(mask)
    path = mask.with_suffix(".meta.json")
    metadata = json.loads(path.read_text(encoding="utf-8"))
    metadata.update(
        annotation_type="weak_polygon_v1",
        mask_sha256=VALIDATOR.sha256_file(mask),
        suitable_for=["qualitative_localization", "adapter_smoke"],
        not_suitable_for=["pixel_iou", "pixel_f1", "training_gold_mask"],
    )
    if promote_to_gold:
        metadata["suitable_for"].append("training_gold_mask")
    path.write_text(json.dumps(metadata), encoding="utf-8")
    report = VALIDATOR.validate(tmp_path, manifest)
    assert report["status"] == ("failed" if promote_to_gold else "passed")


def test_full_mask_not_limited_to_255(tmp_path: Path) -> None:
    manifest, _, _, mask = create_complete_dataset(tmp_path)
    Image.new("L", (4, 3), 1).save(mask)
    path = mask.with_suffix(".meta.json")
    metadata = json.loads(path.read_text(encoding="utf-8"))
    metadata.update(
        annotation_type="weak_polygon_v1", mask_sha256=VALIDATOR.sha256_file(mask)
    )
    path.write_text(json.dumps(metadata), encoding="utf-8")
    report = VALIDATOR.validate(tmp_path, manifest)
    assert any("full mask requires" in error for error in report["errors"])


def test_builder_preserves_global_and_local_mask_capabilities(tmp_path: Path) -> None:
    from scripts import build_smoke_cases as builder

    specs = [
        s
        for s in builder.SMOKE_CASE_SPECS
        if s.case_id in {"case_smoke_001", "case_smoke_004", "case_smoke_012"}
    ]
    records = []
    for index, spec in enumerate(specs):
        pair = tmp_path / "source" / "pairs" / spec.pair_id
        pair.mkdir(parents=True)
        Image.new("RGB", (32, 32), "white").save(pair / "baseline.png")
        Image.new("RGB", (32, 32), "gray").save(pair / "manipulated.png")
        record, _ = builder.build_one_case(
            spec=spec,
            case_index=index,
            source_root=tmp_path / "source",
            cases_root=tmp_path / "cases",
        )
        records.append(record)
        meta = json.loads(
            (
                tmp_path
                / "cases"
                / spec.case_id
                / "annotations"
                / "changed_region_weak_mask.meta.json"
            ).read_text(encoding="utf-8")
        )
        if spec.case_id == "case_smoke_001":
            assert meta["annotation_type"] == "weak_polygon_v1"
            assert "qualitative_localization" in meta["suitable_for"]
        else:
            assert meta["annotation_type"] == "global_comparison_mask_v1"
            assert "qualitative_localization" not in meta["suitable_for"]
        assert meta["review_status"] == "pending_member_a_independent_review"
    manifest = tmp_path / "dataset_manifest.jsonl"
    manifest.write_text("\n".join(json.dumps(r) for r in records), encoding="utf-8")
    assert VALIDATOR.validate(tmp_path, manifest)["status"] == "passed"


def test_checked_in_smoke_masks_satisfy_capability_policy() -> None:
    dataset_root = Path(__file__).parents[1] / "data"
    report = VALIDATOR.validate(dataset_root, dataset_root / "dataset_manifest.jsonl")
    assert report["status"] == "passed", report["errors"]
    assert report["stats"]["decode_valid_mask_count"] == 12
