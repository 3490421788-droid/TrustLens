import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from scripts.prepare_face_frozen_input_supplement import build


def fixture(root: Path) -> tuple[Path, Path]:
    source, release = root / "source", root / "release"
    rows = []
    for number in ("012", "016", "018"):
        case_id = f"case_candidate_real_{number}"
        directory = source / case_id
        directory.mkdir(parents=True)
        refs = []
        for index in (1, 2):
            image_id = f"img_{index:02}"
            path = directory / f"{image_id}.jpg"
            Image.new("RGB", (4, 3), "red").save(path)
            target = release / "case_overrides" / case_id / "images" / f"{image_id}.png"
            target.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(path) as opened:
                opened.convert("RGB").save(target)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            refs.append({"image_id": image_id, "path": path.name, "sha256": digest})
            rows.append(
                {
                    "case_id": case_id,
                    "image_id": image_id,
                    "input_sha256": digest,
                    "output_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                }
            )
        (directory / "case.json").write_text(
            json.dumps({"post": {"images": refs}}), encoding="utf-8"
        )
    (release / "receipt.json").write_text(
        json.dumps({"transforms": rows}), encoding="utf-8"
    )
    return source, release


def test_copies_exact_six_inputs(tmp_path: Path) -> None:
    source, release = fixture(tmp_path)
    result = build(source, release, tmp_path / "output")
    assert len(result["inputs"]) == 6
    assert result["formal_new_cases"] == 0
    for row in result["inputs"]:
        assert (
            hashlib.sha256((tmp_path / "output" / row["path"]).read_bytes()).hexdigest()
            == row["input_sha256"]
        )


def test_changed_input_rejected(tmp_path: Path) -> None:
    source, release = fixture(tmp_path)
    (source / "case_candidate_real_012/img_01.jpg").write_bytes(b"changed")
    with pytest.raises(ValueError, match="FROZEN_INPUT_HASH"):
        build(source, release, tmp_path / "output")


def test_incomplete_set_rejected(tmp_path: Path) -> None:
    source, release = fixture(tmp_path)
    path = release / "receipt.json"
    receipt = json.loads(path.read_text())
    receipt["transforms"].pop()
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="UNEXPECTED_INPUT_SET"):
        build(source, release, tmp_path / "output")
