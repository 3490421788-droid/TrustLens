from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT_PATH = Path(__file__).parents[1] / "scripts" / "model_stability_core.py"
SPEC = importlib.util.spec_from_file_location("model_stability_core", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
CORE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CORE)


def test_stability_report_is_not_application_evidence() -> None:
    report = CORE.run_stability(
        component="fixture_detector",
        iterations=3,
        warmup_iterations=1,
        infer_once=lambda: {"raw_score": 0.25},
        inputs=[{"target_id": "img_01", "sha256": "a" * 64}],
        transform_chain=[{"operation": "decode"}],
        runtime={"device": "cpu"},
    )

    assert report["report_type"] == "internal_raw_model_stability_not_evidence"
    assert report["iterations_completed"] == 3
    assert report["iterations_failed"] == 0
    assert report["output_fingerprint_count"] == 1
    assert report["acceptance"]["passed"] is True
    assert "evidence_id" not in report
    assert "risk_score" not in report


def test_stability_report_records_measured_failures() -> None:
    calls = 0

    def sometimes_fails() -> dict[str, float]:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("fixture failure")
        return {"raw_score": 0.5}

    report = CORE.run_stability(
        component="fixture_detector",
        iterations=3,
        warmup_iterations=0,
        infer_once=sometimes_fails,
        inputs=[{"target_id": "img_01", "sha256": "b" * 64}],
        transform_chain=[],
        runtime={},
    )

    assert report["iterations_completed"] == 2
    assert report["iterations_failed"] == 1
    assert report["failures"][0]["iteration"] == 2
    assert report["acceptance"]["passed"] is False


def test_write_report_refuses_silent_overwrite(tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    CORE.write_report(output, {"status": "first"}, overwrite=False)

    with pytest.raises(FileExistsError):
        CORE.write_report(output, {"status": "second"}, overwrite=False)

    CORE.write_report(output, {"status": "second"}, overwrite=True)
    assert json.loads(output.read_text(encoding="utf-8"))["status"] == "second"


@pytest.mark.parametrize("iterations,warmups", [(0, 0), (1, -1)])
def test_invalid_iteration_counts_are_rejected(iterations: int, warmups: int) -> None:
    with pytest.raises(ValueError):
        CORE.run_stability(
            component="fixture_detector",
            iterations=iterations,
            warmup_iterations=warmups,
            infer_once=dict,
            inputs=[{"target_id": "img_01"}],
            transform_chain=[],
            runtime={},
        )
