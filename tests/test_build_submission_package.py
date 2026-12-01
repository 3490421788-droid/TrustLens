from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import zipfile
from pathlib import Path

import pytest
from PIL import Image

SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "build_submission_package.py"
SPEC = importlib.util.spec_from_file_location("build_submission_package", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
BUILDER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILDER)


def create_valid_dataset(tmp_path: Path) -> tuple[Path, Path]:
    dataset_root = tmp_path / "data"
    case_dir = dataset_root / "processed" / "sample_001"
    post_dir = case_dir / "post"
    post_dir.mkdir(parents=True)
    image_buffer = io.BytesIO()
    Image.new("RGB", (2, 2), color=(128, 64, 32)).save(image_buffer, format="JPEG")
    image_bytes = image_buffer.getvalue()
    (post_dir / "image.jpg").write_bytes(image_bytes)
    case = {
        "schema_version": "1.0",
        "case_id": "sample_001",
        "source_type": "dataset_folder",
        "post": {
            "content": "连续使用7天，细纹全部消失。",
            "images": [
                {
                    "image_id": "img_01",
                    "path": "post/image.jpg",
                    "role": "after",
                    "sha256": hashlib.sha256(image_bytes).hexdigest(),
                }
            ],
        },
        "comments": [
            {
                "comment_id": "c001",
                "text": "真的很好用",
                "timestamp": None,
                "rating": None,
                "account_id_hash": None,
            }
        ],
        "metadata": {
            "platform": "synthetic",
            "product_name": None,
            "ingested_at": "2026-08-05T12:00:00+08:00",
        },
    }
    (case_dir / "case.json").write_text(
        json.dumps(case, ensure_ascii=False), encoding="utf-8"
    )
    manifest_record = {
        "schema_version": "1.0",
        "sample_id": "sample_001",
        "case_path": "processed/sample_001/case.json",
        "source_type": "self_created",
        "source_url_or_generation_source": "unit_test",
        "license_or_permission": "team_owned",
        "original_asset_sha256": [hashlib.sha256(image_bytes).hexdigest()],
        "content_type": ["post", "image", "comments"],
        "ground_truth_label": "manipulated",
        "forgery_type": ["claim_exaggeration"],
        "forgery_steps": ["将28天改为7天"],
        "text_spans": [{"start": 4, "end": 6, "label": "time_claim"}],
        "image_mask_paths": [],
        "comment_cluster_labels": {},
        "generator_or_editor": "unit_test",
        "group_id": "source_001",
        "split": "test",
        "data_version": "test_v1",
    }
    manifest_path = dataset_root / "dataset_manifest.jsonl"
    manifest_path.write_text(
        json.dumps(manifest_record, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return dataset_root, manifest_path


def test_builds_and_revalidates_submission_zip(tmp_path: Path) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    output_dir = tmp_path / "submission"
    zip_path = tmp_path / "submission.zip"

    report = BUILDER.build_submission_package(
        dataset_root, manifest_path, output_dir, zip_path
    )

    assert report["status"] == "passed"
    assert report["sample_count"] == 1
    assert (output_dir / "test_dataset" / "sample_001" / "content.txt").is_file()
    assert (output_dir / "test_dataset" / "sample_001" / "README.txt").is_file()
    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        assert "test_dataset/sample_001/image_1.jpg" in archive.namelist()
        assert "test_dataset/submission_manifest.jsonl" in archive.namelist()


def test_rejects_case_path_traversal(tmp_path: Path) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    record = json.loads(manifest_path.read_text(encoding="utf-8"))
    record["case_path"] = "../outside.json"
    manifest_path.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="unsafe relative path"):
        BUILDER.build_submission_package(
            dataset_root,
            manifest_path,
            tmp_path / "submission",
            tmp_path / "submission.zip",
        )


def test_rejects_case_schema_extra_field(tmp_path: Path) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    case_path = dataset_root / "processed" / "sample_001" / "case.json"
    case = json.loads(case_path.read_text(encoding="utf-8"))
    case["unexpected"] = True
    case_path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="unexpected"):
        BUILDER.build_submission_package(
            dataset_root,
            manifest_path,
            tmp_path / "submission",
            tmp_path / "submission.zip",
        )


def test_rejects_image_modified_after_case_hash_was_recorded(
    tmp_path: Path,
) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    image_path = dataset_root / "processed" / "sample_001" / "post" / "image.jpg"
    image_path.write_bytes(b"modified-image-bytes")

    with pytest.raises(ValueError, match=r"INPUT_HASH_MISMATCH.*img_01"):
        BUILDER.build_submission_package(
            dataset_root,
            manifest_path,
            tmp_path / "submission",
            tmp_path / "submission.zip",
        )


def test_revalidates_hash_after_copy(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    original_copyfile = BUILDER.shutil.copyfile

    def copy_then_corrupt(source: Path, destination: Path) -> str:
        copied_path = original_copyfile(source, destination)
        Path(destination).write_bytes(b"changed-after-copy")
        return copied_path

    monkeypatch.setattr(BUILDER.shutil, "copyfile", copy_then_corrupt)

    with pytest.raises(ValueError, match=r"INPUT_HASH_MISMATCH.*img_01"):
        BUILDER.build_submission_package(
            dataset_root,
            manifest_path,
            tmp_path / "submission",
            tmp_path / "submission.zip",
        )


def test_rejects_image_changed_after_submission_manifest_is_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    original_write_manifest = BUILDER.write_submission_manifest

    def write_manifest_then_corrupt(test_dataset_root: Path) -> object:
        records = original_write_manifest(test_dataset_root)
        (test_dataset_root / "sample_001" / "image_1.jpg").write_bytes(
            b"changed-before-zip"
        )
        return records

    monkeypatch.setattr(
        BUILDER,
        "write_submission_manifest",
        write_manifest_then_corrupt,
    )

    with pytest.raises(ValueError, match=r"INPUT_HASH_MISMATCH.*img_01"):
        BUILDER.build_submission_package(
            dataset_root,
            manifest_path,
            tmp_path / "submission",
            tmp_path / "submission.zip",
        )


def test_rejects_file_added_after_submission_manifest_is_written(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    original_write_manifest = BUILDER.write_submission_manifest

    def write_manifest_then_add_file(test_dataset_root: Path) -> object:
        records = original_write_manifest(test_dataset_root)
        (test_dataset_root / "sample_001" / "unlisted.txt").write_text(
            "not declared in manifest",
            encoding="utf-8",
        )
        return records

    monkeypatch.setattr(
        BUILDER,
        "write_submission_manifest",
        write_manifest_then_add_file,
    )

    with pytest.raises(ValueError, match=r"DATA_INTEGRITY.*manifest file list"):
        BUILDER.build_submission_package(
            dataset_root,
            manifest_path,
            tmp_path / "submission",
            tmp_path / "submission.zip",
        )


def test_rejects_undecodable_image_even_when_registered_hash_matches(
    tmp_path: Path,
) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    image_path = dataset_root / "processed" / "sample_001" / "post" / "image.jpg"
    invalid_bytes = b"not-a-decodable-image"
    image_path.write_bytes(invalid_bytes)
    digest = hashlib.sha256(invalid_bytes).hexdigest()
    case_path = dataset_root / "processed" / "sample_001" / "case.json"
    case = json.loads(case_path.read_text(encoding="utf-8"))
    case["post"]["images"][0]["sha256"] = digest
    case_path.write_text(json.dumps(case), encoding="utf-8")
    record = json.loads(manifest_path.read_text(encoding="utf-8"))
    record["original_asset_sha256"] = [digest]
    manifest_path.write_text(json.dumps(record) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="INPUT_IMAGE_INVALID"):
        BUILDER.build_submission_package(
            dataset_root,
            manifest_path,
            tmp_path / "submission",
            tmp_path / "submission.zip",
        )


def test_rejects_pending_permission_without_publishing_outputs(tmp_path: Path) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    record = json.loads(manifest_path.read_text(encoding="utf-8"))
    record["license_or_permission"] = "competition_use_pending_review"
    manifest_path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    output_dir = tmp_path / "submission"
    zip_path = tmp_path / "submission.zip"

    with pytest.raises(ValueError, match="RELEASE_PERMISSION_NOT_APPROVED"):
        BUILDER.build_submission_package(
            dataset_root, manifest_path, output_dir, zip_path
        )

    assert not output_dir.exists()
    assert not zip_path.exists()


@pytest.mark.parametrize(
    "sensitive_text",
    ["请联系 test@example.com", "手机号 13812345678", "身份证 11010519491231002X"],
)
def test_rejects_obvious_personal_data_without_echoing_value(
    tmp_path: Path, sensitive_text: str
) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    case_path = dataset_root / "processed" / "sample_001" / "case.json"
    case = json.loads(case_path.read_text(encoding="utf-8"))
    case["comments"][0]["text"] = sensitive_text
    case_path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="RELEASE_PRIVACY_FAILED") as error:
        BUILDER.build_submission_package(
            dataset_root,
            manifest_path,
            tmp_path / "submission",
            tmp_path / "submission.zip",
        )

    assert sensitive_text not in str(error.value)


def test_validation_failure_does_not_publish_directory_or_zip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dataset_root, manifest_path = create_valid_dataset(tmp_path)
    output_dir = tmp_path / "submission"
    zip_path = tmp_path / "submission.zip"

    def fail_validation(*args: object, **kwargs: object) -> None:
        raise ValueError("injected validation failure")

    monkeypatch.setattr(BUILDER, "validate_zip", fail_validation)
    with pytest.raises(ValueError, match="injected validation failure"):
        BUILDER.build_submission_package(
            dataset_root, manifest_path, output_dir, zip_path
        )

    assert not output_dir.exists()
    assert not zip_path.exists()
