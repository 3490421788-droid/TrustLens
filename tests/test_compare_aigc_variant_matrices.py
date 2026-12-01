from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.compare_aigc_variant_matrices import build_comparison


def _report(path: Path, drifts: list[float], manifest: str = "m") -> None:
    observations = [
        {
            "variant_id": f"variant_{index}",
            "operation": "jpeg" if index < 2 else "crop",
            "output_sha256": f"sha_{index}",
            "status": "completed",
            "absolute_raw_score_drift": drift,
        }
        for index, drift in enumerate(drifts)
    ]
    path.write_text(
        json.dumps(
            {
                "preview_manifest_sha256": manifest,
                "formal_metric_allowed": False,
                "observations": observations,
            }
        ),
        encoding="utf-8",
    )


def test_comparison_aligns_variants_and_counts_shared_drift(tmp_path: Path) -> None:
    aide = tmp_path / "aide.json"
    co_spy = tmp_path / "co_spy.json"
    _report(aide, [0.9, 0.7, 0.1])
    _report(co_spy, [0.8, 0.2, 0.1])

    report = build_comparison(aide, co_spy)

    assert report["variant_count"] == 3
    assert report["both_high_drift_count"] == 1
    assert report["both_high_drift_rate"] == 0.333333
    jpeg = next(item for item in report["operations"] if item["operation"] == "jpeg")
    assert jpeg["both_high_drift_rate"] == 0.5
    assert report["formal_metric_allowed"] is False


def test_comparison_rejects_different_manifests(tmp_path: Path) -> None:
    aide = tmp_path / "aide.json"
    co_spy = tmp_path / "co_spy.json"
    _report(aide, [0.1], manifest="first")
    _report(co_spy, [0.1], manifest="second")

    with pytest.raises(ValueError, match="different preview manifests"):
        build_comparison(aide, co_spy)
