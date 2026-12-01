from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from scripts.audit_face_admission_payload import audit


def make_case(root: Path, color: str = "red") -> Path:
    directory = root / "case_1"
    directory.mkdir(parents=True)
    path = directory / "image.png"
    Image.new("RGB", (4, 3), color).save(path)
    case = {
        "case_id": "case_1",
        "post": {
            "images": [
                {
                    "image_id": "image_1",
                    "path": "image.png",
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            ]
        },
    }
    (directory / "case.json").write_text(json.dumps(case), encoding="utf-8")
    return path


def test_overlay_first_and_no_admission(tmp_path: Path) -> None:
    first = make_case(tmp_path / "first")
    make_case(tmp_path / "second", "blue")
    result = audit(
        {"cases": [{"case_id": "case_1"}]}, [first.parent.parent, tmp_path / "second"]
    )
    assert result["case_count"] == 1
    assert result["image_count"] == 1
    assert result["formal_new_cases"] == 0
    assert (
        result["cases"][0]["images"][0]["sha256"]
        == hashlib.sha256(first.read_bytes()).hexdigest()
    )


def test_hash_change_rejected(tmp_path: Path) -> None:
    path = make_case(tmp_path)
    Image.new("RGB", (4, 3), "blue").save(path)
    with pytest.raises(ValueError, match="HASH_MISMATCH"):
        audit({"cases": [{"case_id": "case_1"}]}, [tmp_path])


@pytest.mark.parametrize("case_id", ["../other", "..\\other", "C:other", "", ".."])
def test_unsafe_case_id(tmp_path: Path, case_id: str) -> None:
    with pytest.raises(ValueError, match="UNSAFE"):
        audit({"cases": [{"case_id": case_id}]}, [tmp_path])


def test_duplicate_rejected(tmp_path: Path) -> None:
    make_case(tmp_path)
    with pytest.raises(ValueError, match="DUPLICATE_CASE"):
        audit({"cases": [{"case_id": "case_1"}] * 2}, [tmp_path])
