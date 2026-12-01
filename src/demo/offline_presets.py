"""Validate the four synthetic cases reserved for an offline live demo."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from src.schemas import Case


@dataclass(frozen=True)
class OfflinePreset:
    case_id: str
    title: str
    focus: str


OFFLINE_PRESETS = (
    OfflinePreset("case_smoke_001", "痘痘消除与磨皮", "局部移除 / 皮肤平滑"),
    OfflinePreset("case_smoke_004", "光照与曝光误导", "拍摄条件 / 可比性"),
    OfflinePreset("case_smoke_012", "虚构临床语境", "场景替换 / 专业背书"),
    OfflinePreset("case_smoke_011", "下颌几何变形", "人脸几何 / 图文一致性"),
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _validate_preset(data_root: Path, preset: OfflinePreset) -> dict[str, Any]:
    case_root = (data_root / preset.case_id).resolve()
    case_path = case_root / "case.json"
    errors: list[str] = []
    image_results: list[dict[str, object]] = []
    if not case_path.is_file():
        return {
            "case_id": preset.case_id,
            "title": preset.title,
            "focus": preset.focus,
            "status": "failed",
            "errors": ["CASE_JSON_MISSING"],
            "images": [],
        }
    try:
        case = Case.model_validate_json(case_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValidationError, ValueError):
        return {
            "case_id": preset.case_id,
            "title": preset.title,
            "focus": preset.focus,
            "status": "failed",
            "errors": ["CASE_CONTRACT_INVALID"],
            "images": [],
        }
    if case.case_id != preset.case_id:
        errors.append("CASE_ID_MISMATCH")
    if case.source_type != "team_synthetic_pair" or case.metadata.platform != "synthetic":
        errors.append("SYNTHETIC_DISCLOSURE_MISSING")
    if len(case.post.images) != 2:
        errors.append("BEFORE_AFTER_PAIR_REQUIRED")
    for image in case.post.images:
        image_path = (case_root / image.path).resolve()
        contained = image_path.is_relative_to(case_root)
        exists = contained and image_path.is_file()
        actual_sha256 = _sha256(image_path) if exists else None
        matches = actual_sha256 == image.sha256
        if not contained:
            errors.append(f"IMAGE_PATH_ESCAPES_CASE:{image.image_id}")
        elif not exists:
            errors.append(f"IMAGE_MISSING:{image.image_id}")
        elif not matches:
            errors.append(f"IMAGE_SHA256_MISMATCH:{image.image_id}")
        image_results.append(
            {
                "image_id": image.image_id,
                "role": image.role,
                "sha256_matches": matches,
            }
        )
    return {
        "case_id": preset.case_id,
        "title": preset.title,
        "focus": preset.focus,
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "images": image_results,
    }


def build_offline_preset_audit(data_root: Path) -> dict[str, Any]:
    """Return fail-closed readiness for the committed offline demo inputs."""

    resolved_root = data_root.resolve()
    results = [_validate_preset(resolved_root, preset) for preset in OFFLINE_PRESETS]
    failed = [item["case_id"] for item in results if item["status"] != "passed"]
    return {
        "schema_version": "offline_preset_audit_1.0",
        "status": "passed" if not failed else "failed",
        "preset_count": len(results),
        "failed_case_ids": failed,
        "presets": results,
        "presentation_boundary": (
            "These are synthetic preloaded inputs for local real-model analysis, "
            "not precomputed model results or product-efficacy evidence."
        ),
    }


def render_offline_preset_audit(data_root: Path) -> str:
    return json.dumps(
        build_offline_preset_audit(data_root),
        ensure_ascii=True,
        indent=2,
        sort_keys=True,
    )
