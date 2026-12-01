from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(
    "script_name",
    [
        "export_json_schemas.py",
        "export_openapi.py",
        "validate_dataset.py",
        "build_submission_package.py",
        "run_mediapipe_adapter.py",
        "run_ppocr_adapter.py",
        "build_smoke_cases.py",
        "build_annotation_review_sheet.py",
        "run_mediapipe_case_matrix.py",
        "evaluate_evidence_runs.py",
        "run_real_http_smoke.py",
        "validate_evaluation_ground_truth.py",
        "summarize_run_performance.py",
        "build_review_stress_case.py",
        "run_review_adapter.py",
        "run_b_model_stability.py",
        "build_image_variant_preview.py",
        "validate_image_variant_preview.py",
        "build_review_variant_preview.py",
        "validate_review_variant_preview.py",
        "run_aide_variant_matrix.py",
        "run_co_spy_variant_matrix.py",
        "compare_aigc_variant_matrices.py",
        "profile_xmodal_cold_start.py",
        "profile_xmodal_phases.py",
        "audit_repository_release.py",
        "audit_submission_package.py",
        "run_demo_stack.py",
    ],
)
def test_script_supports_direct_help_entrypoint(script_name: str) -> None:
    result = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / script_name), "--help"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )

    assert result.returncode == 0, result.stderr
