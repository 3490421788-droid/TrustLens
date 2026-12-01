from pathlib import Path

import pytest

from scripts.prepare_synthetic_material_review import (
    blind_candidate_content,
    contained,
    prepare,
    remap_manifest,
)
from src.schemas import DatasetManifest


def test_rejects_source_output_overlap(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="OUTPUT_SOURCE_OVERLAP"):
        prepare(tmp_path, tmp_path / "review")


def test_rejects_existing_snapshot_without_touching_it(tmp_path: Path) -> None:
    output = tmp_path / "review"
    output.mkdir()
    sentinel = output / "existing.txt"
    sentinel.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        prepare(tmp_path / "source", output)
    assert sentinel.read_bytes() == b"keep"


def test_reference_escape_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="INPUT_PATH_ESCAPED"):
        contained(tmp_path, "../escape.png")


def test_invalid_candidate_count_does_not_publish(tmp_path: Path) -> None:
    pool = tmp_path / "pool"
    pool.mkdir()
    (pool / "selected_manifest.jsonl").write_bytes(b"")
    output = tmp_path / "review"
    with pytest.raises(ValueError, match="EXPECTED_22_UNIQUE_SELECTED_CASES"):
        prepare(pool, output)
    assert not output.exists()
    assert not output.with_suffix(".zip").exists()


def test_blind_candidate_preserves_advertising_claim() -> None:
    original = "【全合成测试】素材展示瓶子。伪造宣传语：100% SUCCESS。本内容仅用于TrustLens鉴伪测试。"
    assert blind_candidate_content(original) == "图中展示瓶子。宣传表述：100% SUCCESS。"


def test_blind_candidate_observation_has_no_production_wrapper() -> None:
    original = "【全合成观察样本】这是一个虚构的护肤产品，场景为罐子。本帖只描述素材，不作任何真实功效结论。"
    assert blind_candidate_content(original) == "图中展示罐子。"


def test_blind_candidate_preserves_cautious_claim() -> None:
    original = "【全合成克制测试】素材展示瓶子。使用感和实际效果可能存在差异，目前没有充分证据支持确定性结论。"
    assert "目前没有充分证据" in blind_candidate_content(original)


@pytest.mark.parametrize("content", ["新内容", "【全合成测试】不符合已知模板"])
def test_unknown_blind_pattern_is_not_silently_rewritten(content: str) -> None:
    with pytest.raises(ValueError, match="BLIND_CONTENT_PATTERN_UNKNOWN"):
        blind_candidate_content(content)


def test_actual_production_wrapper_and_fictional_metadata_removed() -> None:
    text = "【全合成操纵帖】素材展示fictional adult holding tube。测试宣传语：100% SUCCESS。该内容仅用于TrustLens鉴伪测试。"
    assert (
        blind_candidate_content(text)
        == "图中展示adult holding tube。宣传表述：100% SUCCESS。"
    )


def draft_record(mask: str = "selected_cases/s1/mask.png") -> DatasetManifest:
    return DatasetManifest.model_validate(
        {
            "schema_version": "1.0",
            "sample_id": "s1",
            "case_path": "selected_cases/s1/case.json",
            "source_type": "team_created_fully_synthetic",
            "source_url_or_generation_source": "synthetic",
            "license_or_permission": "pending",
            "original_asset_sha256": ["a" * 64],
            "content_type": ["image"],
            "ground_truth_label": "manipulated",
            "forgery_type": ["edit"],
            "forgery_steps": ["edit"],
            "text_spans": [],
            "image_mask_paths": [mask],
            "comment_cluster_labels": {"c1": "coordinated"},
            "generator_or_editor": "member_b",
            "group_id": "g1",
            "split": "blind_test",
            "data_version": "v1",
        }
    )


def test_manifest_remaps_masks_without_approving_labels_or_splits() -> None:
    source = draft_record()
    result = remap_manifest(source)
    assert result.case_path == "cases/s1/case.json"
    assert result.image_mask_paths == ("cases/s1/mask.png",)
    assert result.ground_truth_label == "indeterminate"
    assert not result.comment_cluster_labels
    assert result.group_id == source.group_id
    assert result.license_or_permission == "pending"
    assert source.split.value == "blind_test"


def test_mask_outside_its_case_is_rejected() -> None:
    with pytest.raises(ValueError, match="MASK_OUTSIDE_CASE"):
        remap_manifest(draft_record("selected_cases/other/mask.png"))
