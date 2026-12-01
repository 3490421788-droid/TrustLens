"""Run one loaded AIDE model across a validated image-variant preview."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_ROOT = PROJECT_ROOT / "scripts"
if str(SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPT_ROOT))

from build_image_variant_preview import validate_preview


def existing_file(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def existing_directory(value: str) -> Path:
    path = Path(value).resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"directory does not exist: {path}")
    return path


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _percentile(values: list[float], quantile: float) -> float:
    if not values:
        raise ValueError("percentile requires values")
    ordered = sorted(values)
    position = (len(ordered) - 1) * quantile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _statistics(values: list[float]) -> dict[str, float | int] | None:
    if not values:
        return None
    return {
        "count": len(values),
        "min": round(min(values), 6),
        "mean": round(sum(values) / len(values), 6),
        "p50": round(_percentile(values, 0.50), 6),
        "p95": round(_percentile(values, 0.95), 6),
        "max": round(max(values), 6),
    }


def _as_float(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field} must be numeric")
    return float(value)


def summarize_observations(
    observations: list[dict[str, object]],
) -> dict[str, object]:
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for observation in observations:
        grouped[str(observation["operation"])].append(observation)
    operation_summaries: list[dict[str, object]] = []
    for operation in sorted(grouped):
        records = grouped[operation]
        successful = [
            record for record in records if record.get("status") == "completed"
        ]
        latencies = [
            _as_float(record["latency_ms"], "latency_ms") for record in successful
        ]
        drifts = [
            _as_float(record["absolute_raw_score_drift"], "absolute_raw_score_drift")
            for record in successful
        ]
        operation_summaries.append(
            {
                "operation": operation,
                "requested": len(records),
                "completed": len(successful),
                "failed": len(records) - len(successful),
                "failure_rate": round(
                    (len(records) - len(successful)) / len(records), 6
                ),
                "latency_ms": _statistics(latencies),
                "absolute_raw_score_drift": _statistics(drifts),
            }
        )
    completed = [item for item in observations if item.get("status") == "completed"]
    return {
        "requested": len(observations),
        "completed": len(completed),
        "failed": len(observations) - len(completed),
        "failure_rate": round(
            (len(observations) - len(completed)) / len(observations), 6
        ),
        "output_fingerprint_count": len(
            {str(item["raw_output_fingerprint"]) for item in completed}
        ),
        "latency_ms": _statistics(
            [_as_float(item["latency_ms"], "latency_ms") for item in completed]
        ),
        "absolute_raw_score_drift": _statistics(
            [
                _as_float(item["absolute_raw_score_drift"], "absolute_raw_score_drift")
                for item in completed
            ]
        ),
        "operations": operation_summaries,
    }


def _source_commit(source_root: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(source_root), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("cannot resolve AIDE source commit")
    return result.stdout.strip()


def _write_report(path: Path, report: dict[str, object]) -> None:
    if path.exists():
        raise FileExistsError(f"output already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def run_matrix(args: argparse.Namespace) -> dict[str, object]:
    import torch

    sys.path.insert(0, str(args.source_root))
    from data.datasets import transform_before_test, transform_train
    from data.dct import DCT_base_Rec_Module
    from models.AIDE import AIDE_Model

    validation = validate_preview(args.preview_root)
    if validation["status"] != "passed":
        raise ValueError(f"variant preview validation failed: {validation}")
    records = [
        json.loads(line)
        for line in (args.preview_root / "manifest.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    dct = DCT_base_Rec_Module()
    aide_model = AIDE_Model(None, None)
    checkpoint = torch.load(args.checkpoint, map_location="cpu")
    aide_model.load_state_dict(checkpoint["model"], strict=True)
    del checkpoint
    gc.collect()
    aide_model = aide_model.cuda().eval()

    def infer(path: Path) -> tuple[float, list[float], float]:
        torch.cuda.synchronize()
        started = time.perf_counter_ns()
        with Image.open(path) as opened:
            image = opened.convert("RGB")
        raw_image = transform_before_test(image)
        dct_parts = dct(raw_image)
        tensor = (
            torch.stack(
                [transform_train(part) for part in dct_parts]
                + [transform_train(raw_image)],
                dim=0,
            )
            .unsqueeze(0)
            .cuda()
        )
        with torch.inference_mode():
            logits = aide_model(tensor)
            probabilities = torch.softmax(logits.float(), dim=1)
        torch.cuda.synchronize()
        latency_ms = (time.perf_counter_ns() - started) / 1_000_000
        raw_logits = [float(value) for value in logits.flatten().tolist()]
        raw_score = float(probabilities.flatten()[1].item())
        del tensor, logits, probabilities
        return raw_score, raw_logits, latency_ms

    parent_scores: dict[str, float] = {}
    parent_latencies: list[float] = []
    for record in records:
        source_sha = str(record["source_sha256"])
        if source_sha in parent_scores:
            continue
        source_path = (
            args.source_root_images / Path(str(record["source_path"]))
        ).resolve()
        source_path.relative_to(args.source_root_images)
        if _sha256_file(source_path) != source_sha:
            raise ValueError(f"source SHA-256 mismatch: {record['source_path']}")
        score, _, latency_ms = infer(source_path)
        parent_scores[source_sha] = score
        parent_latencies.append(latency_ms)

    torch.cuda.reset_peak_memory_stats()
    observations: list[dict[str, object]] = []
    failure_types: Counter[str] = Counter()
    for record in records:
        try:
            output_path = (
                args.preview_root / Path(str(record["output_path"]))
            ).resolve()
            output_path.relative_to(args.preview_root)
            score, logits, latency_ms = infer(output_path)
            parent_score = parent_scores[str(record["source_sha256"])]
            output_fingerprint = hashlib.sha256(
                json.dumps(logits, separators=(",", ":")).encode()
            ).hexdigest()
            observations.append(
                {
                    "variant_id": record["variant_id"],
                    "parent_pair_id": record["parent_pair_id"],
                    "parent_role": record["parent_role"],
                    "operation": record["operation"],
                    "output_sha256": record["output_sha256"],
                    "status": "completed",
                    "latency_ms": round(latency_ms, 6),
                    "parent_raw_score": round(parent_score, 8),
                    "variant_raw_score": round(score, 8),
                    "absolute_raw_score_drift": round(abs(score - parent_score), 8),
                    "raw_output_fingerprint": output_fingerprint,
                }
            )
        except Exception as error:  # noqa: BLE001 - matrix records failures
            failure_type = type(error).__name__
            failure_types[failure_type] += 1
            observations.append(
                {
                    "variant_id": record.get("variant_id"),
                    "parent_pair_id": record.get("parent_pair_id"),
                    "parent_role": record.get("parent_role"),
                    "operation": record.get("operation"),
                    "output_sha256": record.get("output_sha256"),
                    "status": "failed",
                    "failure_type": failure_type,
                }
            )

    peak_memory = torch.cuda.max_memory_allocated() / (1024 * 1024)
    summary = summarize_observations(observations)
    summary["peak_allocated_memory_mib"] = round(peak_memory, 3)
    summary["parent_image_count"] = len(parent_scores)
    summary["parent_latency_ms"] = _statistics(parent_latencies)
    summary["failure_types"] = dict(sorted(failure_types.items()))
    report = {
        "schema_version": "aide_variant_matrix_preview_v1",
        "report_type": "internal_uncalibrated_robustness_preview",
        "runtime": {
            "python": platform.python_version(),
            "torch": torch.__version__,
            "cuda_build": torch.version.cuda,
            "gpu": torch.cuda.get_device_name(0),
            "source_commit": _source_commit(args.source_root),
            "checkpoint_sha256": _sha256_file(args.checkpoint),
        },
        "preview_manifest_sha256": _sha256_file(args.preview_root / "manifest.jsonl"),
        "summary": summary,
        "observations": observations,
        "formal_metric_allowed": False,
        "limitations": [
            "AIDE raw softmax is not a calibrated fake-image probability.",
            "All parents are fully synthetic and lack independent ground truth.",
            "Absolute score drift is diagnostic only, not accuracy degradation.",
            "This local loaded-model matrix is not full-Agent or server performance.",
        ],
    }
    aide_model.cpu()
    gc.collect()
    torch.cuda.empty_cache()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview-root", type=existing_directory, required=True)
    parser.add_argument("--source-root-images", type=existing_directory, required=True)
    parser.add_argument("--source-root", type=existing_directory, required=True)
    parser.add_argument("--checkpoint", type=existing_file, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(f"output already exists: {output}")
    report = run_matrix(args)
    _write_report(output, report)
    summary = report["summary"]
    if not isinstance(summary, dict):
        raise TypeError("report summary must be an object")
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
