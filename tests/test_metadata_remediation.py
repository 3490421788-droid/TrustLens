import io
import json
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin

from scripts.prepare_metadata_remediation import clean_png, prepare
from scripts.validate_dataset import validate


def test_metadata_removed_without_changing_rgb_pixels() -> None:
    image = Image.new("RGB", (8, 5), "red")
    info = PngImagePlugin.PngInfo()
    info.add_text("identity", "private")
    stream = io.BytesIO()
    image.save(stream, format="PNG", pnginfo=info)
    result, chain = clean_png(stream.getvalue())
    with Image.open(io.BytesIO(result)) as decoded:
        assert not decoded.info
        assert decoded.tobytes() == image.tobytes()
    assert chain["pixel_readback_equal"]
    assert not chain["privacy_content_review_complete"]


def test_existing_output_not_overwritten(tmp_path: Path) -> None:
    with pytest.raises(FileExistsError):
        prepare(tmp_path / "source", tmp_path)


def test_source_output_overlap_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="PRIVATE_AND_DISJOINT"):
        prepare(tmp_path, tmp_path / "new")


def test_exif_orientation_preserved_as_displayed_pixels() -> None:
    image = Image.new("RGB", (8, 5), "blue")
    exif = Image.Exif()
    exif[274] = 6
    stream = io.BytesIO()
    image.save(stream, format="PNG", exif=exif)
    result, chain = clean_png(stream.getvalue())
    with Image.open(io.BytesIO(result)) as decoded:
        assert decoded.size == (5, 8)
        assert not decoded.getexif()
    assert chain["input_exif_orientation"] == 6


def test_new_manifest_includes_derivative_hashes(tmp_path: Path) -> None:
    from scripts.prepare_metadata_remediation import digest

    source = tmp_path / "source"
    folder = source / "cases/s1/images"
    folder.mkdir(parents=True)
    stream = io.BytesIO()
    info = PngImagePlugin.PngInfo()
    info.add_text("private", "metadata")
    Image.new("RGB", (3, 2), "red").save(stream, format="PNG", pnginfo=info)
    raw = stream.getvalue()
    (folder / "i1.png").write_bytes(raw)
    case = {
        "schema_version": "1.0",
        "case_id": "s1",
        "source_type": "member_photo",
        "post": {
            "content": "包装核验",
            "images": [
                {
                    "image_id": "i1",
                    "role": "primary",
                    "path": "images/i1.png",
                    "sha256": digest(raw),
                }
            ],
        },
        "comments": [],
        "metadata": {
            "platform": "private",
            "product_name": None,
            "ingested_at": "2026-09-13T12:00:00+08:00",
        },
    }
    (folder.parent / "case.json").write_text(json.dumps(case), encoding="utf-8")
    (source / "admission_index.json").write_text(
        json.dumps([{"sample_id": "s1", "group_id": "g1", "split": None}]),
        encoding="utf-8",
    )
    output = tmp_path / "new"
    prepare(source, output)
    result = validate(output, output / "candidate_manifest_DRAFT.jsonl")
    assert result["status"] == "passed"
    assert not result["errors"]
