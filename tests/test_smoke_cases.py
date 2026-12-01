from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image

from src.schemas import Case, DatasetManifest

PROJECT_ROOT = Path(__file__).parents[1]
DATA_ROOT = PROJECT_ROOT / "data"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_twelve_smoke_cases_have_closed_hash_and_annotation_chains() -> None:
    manifest_records = load_jsonl(DATA_ROOT / "dataset_manifest.jsonl")
    review_records = load_jsonl(DATA_ROOT / "annotation_review_queue.jsonl")

    assert len(manifest_records) == 12
    assert len(review_records) == 12
    assert len({record["sample_id"] for record in manifest_records}) == 12
    assert len({record["group_id"] for record in manifest_records}) == 12
    assert {record["review_status"] for record in review_records} == {"pending"}

    for raw_manifest in manifest_records:
        manifest = DatasetManifest.model_validate(raw_manifest)
        case_path = DATA_ROOT / manifest.case_path
        case = Case.model_validate_json(case_path.read_text(encoding="utf-8"))
        assert case.case_id == manifest.sample_id
        assert len(case.post.images) == 2
        assert len(case.comments) == 2
        assert {image.role for image in case.post.images} == {"before", "after"}

        image_hashes: list[str] = []
        after_size: tuple[int, int] | None = None
        for image in case.post.images:
            image_path = case_path.parent / image.path
            assert sha256_file(image_path) == image.sha256
            image_hashes.append(image.sha256)
            with Image.open(image_path) as decoded:
                decoded.verify()
            if image.role == "after":
                with Image.open(image_path) as decoded:
                    after_size = decoded.size
        assert tuple(image_hashes) == manifest.original_asset_sha256

        assert len(manifest.text_spans) == 1
        span = manifest.text_spans[0]
        assert case.post.content[span.start : span.end]
        assert span.label == "manipulated_claim"

        assert len(manifest.image_mask_paths) == 1
        mask_path = DATA_ROOT / manifest.image_mask_paths[0]
        with Image.open(mask_path) as mask:
            assert mask.mode == "L"
            assert mask.size == after_size
            extrema = mask.getextrema()
            assert extrema is not None and extrema[1] == 255

        meta_path = mask_path.with_name("changed_region_weak_mask.meta.json")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        assert meta["target_image_sha256"] == image_hashes[1]
        assert meta["mask_sha256"] == sha256_file(mask_path)
        assert meta["review_status"] == "pending_member_a_independent_review"
        assert "pixel_iou" in meta["not_suitable_for"]
