"""Compare aligned AIDE and CO-SPY robustness preview observations."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path


def existing_file(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _numeric(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field} must be numeric")
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f"{field} must be finite")
    return numeric


def _mean(values: list[float]) -> float:
    if not values:
        raise ValueError("mean requires values")
    return sum(values) / len(values)


def _pearson(first: list[float], second: list[float]) -> float | None:
    if len(first) != len(second) or len(first) < 2:
        return None
    first_mean = _mean(first)
    second_mean = _mean(second)
    numerator = sum(
        (left - first_mean) * (right - second_mean)
        for left, right in zip(first, second, strict=True)
    )
    first_scale = math.sqrt(sum((value - first_mean) ** 2 for value in first))
    second_scale = math.sqrt(sum((value - second_mean) ** 2 for value in second))
    if first_scale == 0.0 or second_scale == 0.0:
        return None
    return numerator / (first_scale * second_scale)


def _load_observations(
    path: Path,
) -> tuple[dict[str, object], dict[str, dict[str, object]]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise TypeError(f"matrix report must be an object: {path.name}")
    if payload.get("formal_metric_allowed") is not False:
        raise ValueError(f"matrix report must remain preview-only: {path.name}")
    observations = payload.get("observations")
    if not isinstance(observations, list):
        raise TypeError(f"matrix observations must be a list: {path.name}")
    indexed: dict[str, dict[str, object]] = {}
    for observation in observations:
        if not isinstance(observation, dict):
            raise TypeError(f"matrix observation must be an object: {path.name}")
        if observation.get("status") != "completed":
            raise ValueError(f"matrix contains incomplete observation: {path.name}")
        variant_id = str(observation.get("variant_id", ""))
        if not variant_id or variant_id in indexed:
            raise ValueError(f"matrix variant_id values must be unique: {path.name}")
        indexed[variant_id] = observation
    return payload, indexed


def build_comparison(
    aide_path: Path, co_spy_path: Path, *, high_drift_threshold: float = 0.5
) -> dict[str, object]:
    if not 0.0 < high_drift_threshold <= 1.0:
        raise ValueError("high_drift_threshold must be within (0, 1]")
    aide_report, aide = _load_observations(aide_path)
    co_spy_report, co_spy = _load_observations(co_spy_path)
    if aide_report.get("preview_manifest_sha256") != co_spy_report.get(
        "preview_manifest_sha256"
    ):
        raise ValueError("matrix reports reference different preview manifests")
    if set(aide) != set(co_spy):
        raise ValueError("matrix reports do not contain the same variant IDs")

    grouped: dict[str, list[tuple[float, float]]] = defaultdict(list)
    pairs: list[tuple[float, float]] = []
    for variant_id in sorted(aide):
        left = aide[variant_id]
        right = co_spy[variant_id]
        if left.get("output_sha256") != right.get("output_sha256"):
            raise ValueError(f"variant output SHA mismatch: {variant_id}")
        if left.get("operation") != right.get("operation"):
            raise ValueError(f"variant operation mismatch: {variant_id}")
        pair = (
            _numeric(left.get("absolute_raw_score_drift"), "AIDE drift"),
            _numeric(right.get("absolute_raw_score_drift"), "CO-SPY drift"),
        )
        pairs.append(pair)
        grouped[str(left["operation"])].append(pair)

    operations: list[dict[str, object]] = []
    for operation in sorted(grouped):
        values = grouped[operation]
        aide_values = [value[0] for value in values]
        co_spy_values = [value[1] for value in values]
        both_high = sum(
            left >= high_drift_threshold and right >= high_drift_threshold
            for left, right in values
        )
        either_high = sum(
            left >= high_drift_threshold or right >= high_drift_threshold
            for left, right in values
        )
        operations.append(
            {
                "operation": operation,
                "count": len(values),
                "aide_mean_absolute_drift": round(_mean(aide_values), 6),
                "co_spy_mean_absolute_drift": round(_mean(co_spy_values), 6),
                "drift_pearson": (
                    round(correlation, 6)
                    if (correlation := _pearson(aide_values, co_spy_values)) is not None
                    else None
                ),
                "both_high_drift_count": both_high,
                "both_high_drift_rate": round(both_high / len(values), 6),
                "either_high_drift_count": either_high,
                "either_high_drift_rate": round(either_high / len(values), 6),
            }
        )
    aide_values = [value[0] for value in pairs]
    co_spy_values = [value[1] for value in pairs]
    both_high = sum(
        left >= high_drift_threshold and right >= high_drift_threshold
        for left, right in pairs
    )
    return {
        "schema_version": "aigc_variant_comparison_preview_v1",
        "report_type": "internal_uncalibrated_shared_drift_diagnostic",
        "preview_manifest_sha256": aide_report["preview_manifest_sha256"],
        "aide_report_sha256": _sha256_file(aide_path),
        "co_spy_report_sha256": _sha256_file(co_spy_path),
        "variant_count": len(pairs),
        "high_drift_threshold": high_drift_threshold,
        "threshold_semantics": "diagnostic_absolute_raw_score_delta_only",
        "aide_co_spy_drift_pearson": (
            round(correlation, 6)
            if (correlation := _pearson(aide_values, co_spy_values)) is not None
            else None
        ),
        "both_high_drift_count": both_high,
        "both_high_drift_rate": round(both_high / len(pairs), 6),
        "operations": operations,
        "formal_metric_allowed": False,
        "limitations": [
            "The 0.5 threshold is diagnostic and is not a calibrated decision threshold.",
            "Shared raw-score drift is not shared classification error without ground truth.",
            "All parents are fully synthetic preview assets.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--aide", type=existing_file, required=True)
    parser.add_argument("--co-spy", type=existing_file, required=True)
    parser.add_argument("--high-drift-threshold", type=float, default=0.5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(f"output already exists: {output}")
    report = build_comparison(
        args.aide, args.co_spy, high_drift_threshold=args.high_drift_threshold
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f".{output.name}.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
