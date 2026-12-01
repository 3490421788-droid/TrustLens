from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from scripts.build_image_variant_preview import RECIPES, build_preview, validate_preview


def _write_source(root: Path) -> None:
    pair = root / "pairs" / "pair_001"
    pair.mkdir(parents=True)
    Image.new("RGB", (32, 24), (40, 80, 120)).save(pair / "baseline.png")
    Image.new("RGB", (32, 24), (120, 80, 40)).save(pair / "manipulated.png")
    (root / "manifest.jsonl").write_text(
        json.dumps(
            {
                "pair_id": "pair_001",
                "baseline_image": "pairs/pair_001/baseline.png",
                "manipulated_image": "pairs/pair_001/manipulated.png",
            }
        )
        + "\n",
        encoding="utf-8",
    )


def test_build_preview_is_complete_deterministic_and_not_admitted(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    _write_source(source)
    first = tmp_path / "first"
    second = tmp_path / "second"

    first_summary = build_preview(source, first)
    second_summary = build_preview(source, second)

    assert first_summary == second_summary
    assert first_summary["variant_count"] == len(RECIPES) * 2
    assert first_summary["formal_admission_count"] == 0
    assert (first / "manifest.jsonl").read_bytes() == (
        second / "manifest.jsonl"
    ).read_bytes()
    records = [
        json.loads(line)
        for line in (first / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len({record["variant_id"] for record in records}) == len(records)
    assert all(record["formal_admission"] is False for record in records)
    assert all((first / record["output_path"]).is_file() for record in records)
    assert {record["operation"] for record in records} >= {
        "jpeg_q60",
        "resize_roundtrip_50",
        "center_crop_85",
        "watermark_overlay",
        "screenshot_simulation",
        "webp_q80",
        "platform_double_jpeg",
        "chat_screenshot_png",
    }
    formats_by_operation = {
        record["operation"]: record["container_format"] for record in records
    }
    assert formats_by_operation["webp_q80"] == "WEBP"
    assert formats_by_operation["platform_double_jpeg"] == "JPEG"
    assert formats_by_operation["chat_screenshot_png"] == "PNG"
    assert validate_preview(first)["status"] == "passed"

    first_output = first / records[0]["output_path"]
    first_output.write_bytes(b"corrupt")
    failed = validate_preview(first)
    assert failed["status"] == "failed"
    assert failed["error_count"] >= 2


def test_build_preview_refuses_overwrite(tmp_path: Path) -> None:
    source = tmp_path / "source"
    _write_source(source)
    output = tmp_path / "output"
    build_preview(source, output)

    try:
        build_preview(source, output)
    except FileExistsError:
        pass
    else:
        raise AssertionError("existing output must not be overwritten")


def test_validate_preview_rejects_declared_container_format_mismatch(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    _write_source(source)
    output = tmp_path / "output"
    build_preview(source, output)
    manifest = output / "manifest.jsonl"
    records = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines()]
    records[0]["container_format"] = "GIF"
    manifest.write_text(
        "".join(json.dumps(record, sort_keys=True) + "\n" for record in records),
        encoding="utf-8",
    )

    report = validate_preview(output)

    assert report["status"] == "failed"
    assert any("decoded container format mismatch" in error for error in report["errors"])
