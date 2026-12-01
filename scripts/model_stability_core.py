"""Shared helpers for B-side raw model stability checks.

The report produced here is deliberately not an application Run, Report, or
Evidence object. It records model-native outputs before the A-side schemas are
available.
"""

# Python 3.8 runs IML-ViT, so Optional is required instead of PEP 604 unions.
# ruff: noqa: UP045

from __future__ import annotations

import hashlib
import json
import math
import platform
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

SCHEMA_VERSION = "b_model_stability_v1"
REPORT_TYPE = "internal_raw_model_stability_not_evidence"


def sha256_bytes(value: bytes) -> str:
    """Return a lowercase SHA-256 digest for exact bytes."""
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    """Hash a file without loading the whole file into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    """Return an ISO-8601 timestamp with an explicit UTC offset."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def percentile(values: Sequence[float], quantile: float) -> float:
    """Calculate a linearly interpolated percentile without NumPy."""
    if not values:
        raise ValueError("percentile requires at least one value")
    if not 0.0 <= quantile <= 1.0:
        raise ValueError("quantile must be between 0 and 1")

    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower_index = math.floor(position)
    upper_index = math.ceil(position)
    if lower_index == upper_index:
        return float(ordered[lower_index])
    weight = position - lower_index
    return float(ordered[lower_index] * (1.0 - weight) + ordered[upper_index] * weight)


def output_fingerprint(raw_output: Mapping[str, Any]) -> str:
    """Fingerprint a JSON-compatible raw output summary."""
    payload = json.dumps(
        raw_output,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return sha256_bytes(payload)


def python_runtime() -> dict[str, Any]:
    """Return runtime details available in every isolated environment."""
    return {
        "python": platform.python_version(),
        "python_executable": sys.executable,
        "platform": platform.platform(),
    }


def summarize_latencies(latencies_ms: Sequence[float]) -> Optional[dict[str, float]]:
    """Return latency statistics, or None when every measured run failed."""
    if not latencies_ms:
        return None
    return {
        "min": round(min(latencies_ms), 4),
        "mean": round(sum(latencies_ms) / len(latencies_ms), 4),
        "p50": round(percentile(latencies_ms, 0.50), 4),
        "p95": round(percentile(latencies_ms, 0.95), 4),
        "max": round(max(latencies_ms), 4),
    }


def run_stability(
    *,
    component: str,
    iterations: int,
    warmup_iterations: int,
    infer_once: Callable[[], Mapping[str, Any]],
    inputs: Sequence[Mapping[str, Any]],
    transform_chain: Sequence[Mapping[str, Any]],
    runtime: Mapping[str, Any],
    synchronize: Optional[Callable[[], None]] = None,
    reset_peak_memory: Optional[Callable[[], None]] = None,
    peak_memory_mib: Optional[Callable[[], float]] = None,
) -> dict[str, Any]:
    """Run one loaded model repeatedly and return a compact stability report."""
    if not component.strip():
        raise ValueError("component must not be empty")
    if iterations < 1:
        raise ValueError("iterations must be at least 1")
    if warmup_iterations < 0:
        raise ValueError("warmup_iterations must not be negative")
    if not inputs:
        raise ValueError("at least one input reference is required")

    started_at = utc_now()
    for _ in range(warmup_iterations):
        infer_once()
        if synchronize is not None:
            synchronize()

    if reset_peak_memory is not None:
        reset_peak_memory()

    latencies_ms: list[float] = []
    failures: list[dict[str, Any]] = []
    fingerprints: list[str] = []
    first_output: Optional[Mapping[str, Any]] = None
    last_output: Optional[Mapping[str, Any]] = None

    for iteration in range(1, iterations + 1):
        try:
            if synchronize is not None:
                synchronize()
            started_ns = time.perf_counter_ns()
            raw_output = dict(infer_once())
            if synchronize is not None:
                synchronize()
            elapsed_ms = (time.perf_counter_ns() - started_ns) / 1_000_000
            fingerprint = output_fingerprint(raw_output)
        except Exception as exc:  # noqa: BLE001 - failures are part of the report
            failures.append(
                {
                    "iteration": iteration,
                    "exception_type": type(exc).__name__,
                    "message": str(exc),
                }
            )
            continue

        latencies_ms.append(elapsed_ms)
        fingerprints.append(fingerprint)
        if first_output is None:
            first_output = raw_output
        last_output = raw_output

    completed = len(latencies_ms)
    peak_value = peak_memory_mib() if peak_memory_mib is not None else None
    return {
        "schema_version": SCHEMA_VERSION,
        "report_type": REPORT_TYPE,
        "component": component,
        "started_at": started_at,
        "finished_at": utc_now(),
        "inputs": [dict(item) for item in inputs],
        "transform_chain": [dict(item) for item in transform_chain],
        "runtime": dict(runtime),
        "warmup_iterations": warmup_iterations,
        "iterations_requested": iterations,
        "iterations_completed": completed,
        "iterations_failed": len(failures),
        "latency_ms": summarize_latencies(latencies_ms),
        "peak_allocated_memory_mib": (
            round(peak_value, 3) if peak_value is not None else None
        ),
        "output_fingerprint_count": len(set(fingerprints)),
        "first_raw_output": first_output,
        "last_raw_output": last_output,
        "failures": failures,
        "acceptance": {
            "zero_failures": not failures,
            "all_requested_runs_completed": completed == iterations,
            "passed": not failures and completed == iterations,
        },
    }


def write_report(path: Path, report: Mapping[str, Any], overwrite: bool) -> None:
    """Write a UTF-8 JSON report without silently replacing prior evidence."""
    if path.exists() and not overwrite:
        raise FileExistsError(f"output already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_name(f".{path.name}.tmp")
    temporary_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)
