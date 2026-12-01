"""Audit a saved real-model snapshot before it is used in a demo or recording."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any, cast

from src.evaluation import build_evaluation_report

SECRET_KEYS = {
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "password",
    "secret",
    "token",
}
WINDOWS_PATH = re.compile(r"(?i)(?:^|[\s'\"])(?:[a-z]:[\\/]|\\\\)")
SECRET_VALUE = re.compile(r"(?i)(?:bearer\s+[a-z0-9._-]+|sk-[a-z0-9_-]{12,})")


def _walk(value: object, path: str = "$") -> Iterable[tuple[str, str | None, object]]:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            yield child_path, str(key), child
            yield from _walk(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            child_path = f"{path}[{index}]"
            yield child_path, None, child
            yield from _walk(child, child_path)


def _sensitive_findings(payload: dict[str, Any]) -> list[dict[str, str]]:
    findings: list[dict[str, str]] = []
    for path, key, value in _walk(payload):
        normalized_key = key.casefold() if key else ""
        if normalized_key in SECRET_KEYS or any(
            normalized_key.endswith(f"_{suffix}") for suffix in SECRET_KEYS
        ):
            findings.append({"path": path, "reason": "secret_like_key"})
        if not isinstance(value, str):
            continue
        if WINDOWS_PATH.search(value):
            findings.append({"path": path, "reason": "absolute_windows_path"})
        if value.startswith("/"):
            findings.append({"path": path, "reason": "absolute_posix_path"})
        if "private_intake" in value.casefold():
            findings.append({"path": path, "reason": "private_intake_reference"})
        if SECRET_VALUE.search(value):
            findings.append({"path": path, "reason": "secret_like_value"})
    return findings


def _check(status: str, detail: str) -> dict[str, str]:
    return {"status": status, "detail": detail}


def build_demo_snapshot_audit(
    *,
    manifest_path: Path,
    dataset_root: Path,
    snapshot_path: Path,
    artifact_root: Path,
    expected_modules: int = 8,
) -> dict[str, Any]:
    """Return fail-closed demo readiness without copying the source snapshot."""
    payload = json.loads(snapshot_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError("snapshot must contain a JSON object")
    readiness = cast(
        dict[str, Any],
        build_evaluation_report(
            manifest_path=manifest_path,
            dataset_root=dataset_root,
            snapshot_paths=(snapshot_path,),
            artifact_root=artifact_root,
        ),
    )
    summary = readiness["pipeline_snapshots"][0]
    run = payload.get("run")
    evidence = payload.get("evidence")
    if not isinstance(run, dict) or not isinstance(evidence, list):
        raise TypeError("snapshot run/evidence shape is invalid")
    modules = run.get("modules")
    if not isinstance(modules, list):
        raise TypeError("snapshot run.modules must be a list")

    sensitive = _sensitive_findings(payload)
    fixture_producers = sorted(
        str(item.get("evidence_id", "unknown"))
        for item in evidence
        if isinstance(item, dict)
        and isinstance(item.get("producer"), dict)
        and item["producer"].get("role") == "demo_fixture"
    )
    uncalibrated = sum(
        1
        for item in evidence
        if isinstance(item, dict)
        and isinstance(item.get("score"), dict)
        and item["score"].get("calibrated_score") is None
    )
    completed_modules = sum(
        isinstance(module, dict) and module.get("status") == "completed"
        for module in modules
    )
    fallback_modules = sorted(
        str(module.get("module_name", "unknown"))
        for module in modules
        if isinstance(module, dict) and module.get("fallback_used") is True
    )
    checks = {
        "contract_references_and_artifacts": _check(
            "passed"
            if readiness["engineering_reliability"]["status"] == "passed"
            else "failed",
            "Run/Evidence/Report contracts, references and Artifact SHA-256.",
        ),
        "real_runtime_profile": _check(
            "passed" if run.get("runtime_profile") == "local_fallback" else "failed",
            f"runtime_profile={run.get('runtime_profile')}",
        ),
        "expected_module_completion": _check(
            "passed"
            if len(modules) == expected_modules
            and completed_modules == expected_modules
            else "failed",
            f"completed={completed_modules}, expected={expected_modules}",
        ),
        "no_business_fallback": _check(
            "passed" if not fallback_modules else "failed",
            "none" if not fallback_modules else ",".join(fallback_modules),
        ),
        "no_fixture_evidence": _check(
            "passed" if not fixture_producers else "failed",
            "none" if not fixture_producers else ",".join(fixture_producers),
        ),
        "presentation_privacy": _check(
            "passed" if not sensitive else "failed",
            f"sensitive_findings={len(sensitive)}",
        ),
        "metric_overclaim_guard": _check(
            "passed"
            if all(
                gate["status"] == "blocked"
                for gate in readiness["formal_metric_gates"].values()
            )
            else "failed",
            "Formal metrics must remain blocked without approved GroundTruth.",
        ),
    }
    failed = sorted(
        name for name, check in checks.items() if check["status"] != "passed"
    )
    return {
        "schema_version": "demo_snapshot_audit_1.0",
        "status": "passed" if not failed else "failed",
        "snapshot_sha256": hashlib.sha256(snapshot_path.read_bytes()).hexdigest(),
        "run_id": run.get("run_id"),
        "case_id": payload.get("case_id"),
        "checks": checks,
        "failed_checks": failed,
        "sensitive_findings": sensitive,
        "summary": {
            "module_count": len(modules),
            "evidence_count": len(evidence),
            "artifact_count": summary["artifact_count"],
            "uncalibrated_evidence_count": uncalibrated,
        },
        "required_on_screen_disclosures": [
            "未校准排序分不是造假概率。",
            "工程链路通过不等于检测准确率通过。",
            "当前 synthetic smoke 与 weak polygon 不支持正式效果结论。",
            "预跑快照必须明确标注为预跑，不得称为现场实时推理。",
        ],
    }
