from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest

import src.demo.snapshot_audit as audit_module
from src.demo.snapshot_audit import _sensitive_findings, build_demo_snapshot_audit


def _payload() -> dict[str, object]:
    return {
        "case_id": "case_001",
        "run": {
            "run_id": "run_001",
            "runtime_profile": "local_fallback",
            "modules": [
                {
                    "module_name": f"module_{index}",
                    "status": "completed",
                    "fallback_used": False,
                }
                for index in range(8)
            ],
        },
        "evidence": [
            {
                "evidence_id": f"ev_{index}",
                "producer": {"role": "formal_adapter"},
                "score": {"calibrated_score": None},
            }
            for index in range(8)
        ],
    }


def _readiness(gate_status: str = "blocked") -> dict[str, object]:
    return {
        "engineering_reliability": {"status": "passed"},
        "pipeline_snapshots": [{"artifact_count": 14}],
        "formal_metric_gates": {
            "case_classification_metrics": {"status": gate_status},
            "pixel_localization_metrics": {"status": "blocked"},
        },
    }


def _audit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: dict[str, object]
) -> dict[str, object]:
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(
        audit_module, "build_evaluation_report", lambda **_: _readiness()
    )
    return build_demo_snapshot_audit(
        manifest_path=tmp_path / "manifest.jsonl",
        dataset_root=tmp_path,
        snapshot_path=snapshot,
        artifact_root=tmp_path,
    )


def test_sensitive_scan_accepts_relative_artifact_and_model_revisions() -> None:
    payload = {
        "artifact": {"path": "artifacts/case/evidence/raw.json"},
        "producer": {"model_revision": "source=abc:checkpoint=def"},
    }

    assert _sensitive_findings(payload) == []


def test_sensitive_scan_reports_paths_and_credentials_without_values() -> None:
    payload = {
        "model_path": r"J:\trustlens\models\private",
        "nested": {"api_key": "do-not-repeat", "note": "Bearer hidden-token"},
        "source": "private_intake/batch/image.png",
    }

    findings = _sensitive_findings(payload)

    assert {item["reason"] for item in findings} == {
        "absolute_windows_path",
        "secret_like_key",
        "secret_like_value",
        "private_intake_reference",
    }
    assert all("do-not-repeat" not in str(item) for item in findings)


def test_complete_real_snapshot_is_demo_ready(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = _audit(tmp_path, monkeypatch, _payload())

    assert report["status"] == "passed"
    assert report["failed_checks"] == []
    assert report["summary"]["uncalibrated_evidence_count"] == 8  # type: ignore[index]


def test_fixture_fallback_and_sensitive_path_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payload = _payload()
    run = cast(dict[str, Any], payload["run"])
    modules = cast(list[dict[str, Any]], run["modules"])
    evidence = cast(list[dict[str, Any]], payload["evidence"])
    modules[0]["fallback_used"] = True
    evidence[0]["producer"]["role"] = "demo_fixture"
    payload["debug_path"] = r"J:\private_intake\secret.json"
    report = _audit(tmp_path, monkeypatch, payload)

    assert report["status"] == "failed"
    assert set(cast(list[str], report["failed_checks"])) == {
        "no_business_fallback",
        "no_fixture_evidence",
        "presentation_privacy",
    }
