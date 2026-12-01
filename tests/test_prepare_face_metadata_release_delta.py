import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from scripts.prepare_face_metadata_release_delta import prepare
from tests.test_audit_face_admission_payload import make_case


def test_sensitive_exif_derivative_is_clean_and_pixels_equal(tmp_path: Path) -> None:
    directory = tmp_path / "source" / "case_1"
    directory.mkdir(parents=True)
    image = Image.new("RGB", (4, 3), "red")
    exif = Image.Exif()
    exif[315] = "fixture-author"
    source = directory / "image.jpg"
    image.save(source, exif=exif)
    payload = source.read_bytes()
    case = {
        "case_id": "case_1",
        "post": {
            "images": [
                {
                    "image_id": "image_1",
                    "path": "image.jpg",
                    "sha256": hashlib.sha256(payload).hexdigest(),
                }
            ]
        },
    }
    (directory / "case.json").write_text(json.dumps(case), encoding="utf-8")
    receipt = prepare(
        {"cases": [{"case_id": "case_1"}]}, [tmp_path / "source"], tmp_path / "output"
    )
    assert receipt["image_count"] == 1
    assert receipt["transforms"][0]["oriented_rgb_pixels_equal"]
    assert source.read_bytes() == payload
    with Image.open(
        tmp_path / "output/case_overrides/case_1/images/image_1.png"
    ) as result:
        assert not result.getexif()
        assert not result.info


def test_clean_payload_requires_no_derivatives(tmp_path: Path) -> None:
    make_case(tmp_path / "source")
    receipt = prepare(
        {"cases": [{"case_id": "case_1"}]}, [tmp_path / "source"], tmp_path / "output"
    )
    assert receipt["image_count"] == 0
    assert receipt["formal_new_cases"] == 0
    assert receipt["independent_derivative_review_pending"]


def test_refuses_existing_output(tmp_path: Path) -> None:
    make_case(tmp_path / "source")
    with pytest.raises(FileExistsError):
        prepare({"cases": [{"case_id": "case_1"}]}, [tmp_path / "source"], tmp_path)
