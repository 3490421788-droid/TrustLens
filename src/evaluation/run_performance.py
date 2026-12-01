"""Aggregate saved Run contracts without overstating performance readiness."""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import datetime, timezone

from src.schemas import Run
from src.schemas.run import ModuleRun


def _percentile(values: Sequence[int], quantile: float) -> float:
    if not values:
        raise ValueError("percentile requires at least one value")
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    weight = position - lower
    return float(ordered[lower] * (1.0 - weight) + ordered[upper] * weight)


def _latencies(values: Sequence[int]) -> dict[str, float | int] | None:
    if not values:
        return None
    return {
        "count": len(values),
        "min_ms": min(values),
        "p50_ms": round(_percentile(values, 0.50), 2),
        "p95_ms": round(_percentile(values, 0.95), 2),
        "max_ms": max(values),
    }


def _configuration_fingerprint(run: Run) -> str:
    configuration = {
        "runtime_profile": run.runtime_profile.value,
        "modules": [
            {"module_name": module.module_name, "model_profile": module.model_profile}
            for module in run.modules
        ],
    }
    encoded = json.dumps(
        configuration, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _group_summary(
    records: Sequence[tuple[str, Run]], minimum_runs: int
) -> dict[str, object]:
    first = records[0][1]
    run_statuses = Counter(run.status.value for _, run in records)
    completed = run_statuses["completed"]
    unsuccessful = len(records) - completed
    fallback_runs = sum(
        any(module.fallback_used for module in run.modules) for _, run in records
    )
    duration_values = [
        run.duration_ms for _, run in records if run.duration_ms is not None
    ]
    module_records: dict[str, list[ModuleRun]] = defaultdict(list)
    for _, run in records:
        for module in run.modules:
            module_records[module.module_name].append(module)

    module_summaries: list[dict[str, object]] = []
    for module_name in [module.module_name for module in first.modules]:
        modules = module_records[module_name]
        durations = [
            module.duration_ms for module in modules if module.duration_ms is not None
        ]
        status_counts = Counter(module.status.value for module in modules)
        failures = status_counts["failed"] + status_counts["timed_out"]
        fallbacks = sum(module.fallback_used for module in modules)
        module_summaries.append(
            {
                "module_name": module_name,
                "observation_count": len(modules),
                "status_counts": dict(sorted(status_counts.items())),
                "failure_count": failures,
                "failure_rate": round(failures / len(modules), 6),
                "fallback_count": fallbacks,
                "fallback_rate": round(fallbacks / len(modules), 6),
                "duration": _latencies(durations),
            }
        )

    duration_complete = len(duration_values) == len(records)
    enough_runs = len(records) >= minimum_runs
    eligible = enough_runs and duration_complete
    reasons: list[str] = []
    if not enough_runs:
        reasons.append(f"requires at least {minimum_runs} comparable runs")
    if not duration_complete:
        reasons.append("one or more runs lack terminal duration_ms")

    return {
        "configuration_fingerprint": _configuration_fingerprint(first),
        "runtime_profile": first.runtime_profile.value,
        "module_names": [module.module_name for module in first.modules],
        "observation_count": len(records),
        "input_labels": sorted(label for label, _ in records),
        "run_status_counts": dict(sorted(run_statuses.items())),
        "completed_count": completed,
        "failure_count": unsuccessful,
        "failure_rate": round(unsuccessful / len(records), 6),
        "fallback_run_count": fallback_runs,
        "fallback_run_rate": round(fallback_runs / len(records), 6),
        "duration": _latencies(duration_values),
        "modules": module_summaries,
        "sample_gate": {
            "status": "passed" if eligible else "insufficient_runs",
            "minimum_comparable_runs": minimum_runs,
            "formal_performance_claim_allowed": eligible,
            "reasons": reasons,
        },
    }


def build_run_performance_report(
    records: Sequence[tuple[str, Run]], *, minimum_runs: int = 20
) -> dict[str, object]:
    """Group comparable configurations and summarize descriptive timings."""
    if minimum_runs < 1:
        raise ValueError("minimum_runs must be positive")
    if not records:
        raise ValueError("at least one Run is required")
    run_ids = [run.run_id for _, run in records]
    if len(set(run_ids)) != len(run_ids):
        raise ValueError("run_id values must be unique")

    grouped: dict[str, list[tuple[str, Run]]] = defaultdict(list)
    for label, run in records:
        grouped[_configuration_fingerprint(run)].append((label, run))
    groups = [
        _group_summary(grouped[fingerprint], minimum_runs)
        for fingerprint in sorted(grouped)
    ]
    eligible_groups = 0
    for group in groups:
        sample_gate = group["sample_gate"]
        assert isinstance(sample_gate, dict)
        eligible_groups += bool(sample_gate["formal_performance_claim_allowed"])
    return {
        "schema_version": "run_performance_summary_v1",
        "report_type": "descriptive_saved_run_performance",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "observation_count": len(records),
        "configuration_count": len(groups),
        "minimum_comparable_runs": minimum_runs,
        "eligible_configuration_count": eligible_groups,
        "formal_performance_claim_allowed": eligible_groups > 0,
        "status": "ready" if eligible_groups else "insufficient_runs",
        "measurement_scope": {
            "source": "saved validated Run contracts",
            "peak_vram_mib": None,
            "peak_vram_status": "not_recorded_in_run_contract",
            "warning": (
                "P50/P95 values below are descriptive only until a configuration "
                "passes the comparable-run sample gate."
            ),
        },
        "configurations": groups,
    }
