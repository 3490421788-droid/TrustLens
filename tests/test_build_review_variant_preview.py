from __future__ import annotations

import json
from pathlib import Path

from scripts.build_review_variant_preview import build_preview, validate_preview

PROJECT_ROOT = Path(__file__).parents[1]


def test_build_review_preview_is_valid_and_not_admitted(tmp_path: Path) -> None:
    output = tmp_path / "preview"
    summary = build_preview(
        PROJECT_ROOT / "data",
        PROJECT_ROOT / "data" / "dataset_manifest.jsonl",
        output,
        target_count=20,
    )

    assert summary["variant_count"] == 20
    assert summary["formal_admission_count"] == 0
    assert validate_preview(output)["status"] == "passed"
    records = [
        json.loads(line)
        for line in (output / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len({record["variant_id"] for record in records}) == 20
    assert all(record["formal_admission"] is False for record in records)
    assert {record["parent_split"] for record in records} == {"validation"}


def test_validate_review_preview_detects_comment_tampering(tmp_path: Path) -> None:
    output = tmp_path / "preview"
    build_preview(
        PROJECT_ROOT / "data",
        PROJECT_ROOT / "data" / "dataset_manifest.jsonl",
        output,
        target_count=2,
    )
    records = [
        json.loads(line)
        for line in (output / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    records[0]["comments"][0]["text"] = "tampered"
    (output / "manifest.jsonl").write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )

    report = validate_preview(output)

    assert report["status"] == "failed"
    assert any("comments SHA-256 mismatch" in error for error in report["errors"])
