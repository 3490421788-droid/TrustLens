from __future__ import annotations

import json
import shutil
from pathlib import Path

from src.demo.offline_presets import OFFLINE_PRESETS, build_offline_preset_audit

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _copy_presets(destination: Path) -> None:
    for preset in OFFLINE_PRESETS:
        shutil.copytree(
            PROJECT_ROOT / "data/cases" / preset.case_id,
            destination / preset.case_id,
        )


def test_committed_offline_presets_are_hash_closed() -> None:
    report = build_offline_preset_audit(PROJECT_ROOT / "data/cases")

    assert report["status"] == "passed"
    assert report["preset_count"] == 4
    assert report["failed_case_ids"] == []
    assert all(item["status"] == "passed" for item in report["presets"])


def test_offline_preset_audit_fails_on_image_drift(tmp_path: Path) -> None:
    data_root = tmp_path / "cases"
    _copy_presets(data_root)
    target = data_root / OFFLINE_PRESETS[0].case_id / "images/after.png"
    target.write_bytes(target.read_bytes() + b"tampered")

    report = build_offline_preset_audit(data_root)

    assert report["status"] == "failed"
    assert report["failed_case_ids"] == [OFFLINE_PRESETS[0].case_id]
    first = report["presets"][0]
    assert "IMAGE_SHA256_MISMATCH:img_after" in first["errors"]


def test_offline_preset_audit_rejects_missing_synthetic_disclosure(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / "cases"
    _copy_presets(data_root)
    case_path = data_root / OFFLINE_PRESETS[1].case_id / "case.json"
    payload = json.loads(case_path.read_text(encoding="utf-8"))
    payload["source_type"] = "unknown"
    case_path.write_text(json.dumps(payload), encoding="utf-8")

    report = build_offline_preset_audit(data_root)

    assert report["status"] == "failed"
    second = report["presets"][1]
    assert "SYNTHETIC_DISCLOSURE_MISSING" in second["errors"]
