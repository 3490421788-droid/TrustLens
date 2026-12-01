"""Measure frozen SigLIP and Qwen cold-start cost without running inference."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from time import perf_counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def existing_directory(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"directory does not exist: {path}")
    return path


def _percentile(values: Sequence[float], quantile: float) -> float:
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


def summarize_measurements(values: Sequence[float]) -> dict[str, float | int]:
    if not values:
        raise ValueError("at least one measurement is required")
    return {
        "count": len(values),
        "min_ms": round(min(values), 6),
        "p50_ms": round(_percentile(values, 0.50), 6),
        "p95_ms": round(_percentile(values, 0.95), 6),
        "max_ms": round(max(values), 6),
    }


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _weight_file_references(model_root: Path) -> list[dict[str, object]]:
    paths = sorted(model_root.glob("*.safetensors"))
    if not paths:
        raise FileNotFoundError(f"no safetensors weights found: {model_root}")
    return [
        {
            "path": path.name,
            "size_bytes": path.stat().st_size,
            "sha256": _sha256_file(path),
        }
        for path in paths
    ]


def _measure_model_loads(
    factory: Callable[[], object],
    *,
    iterations: int,
) -> tuple[list[float], list[float]]:
    import torch

    durations: list[float] = []
    peak_allocated: list[float] = []
    for _ in range(iterations):
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        instance = factory()
        started = perf_counter()
        try:
            instance.prepare()  # type: ignore[attr-defined]
            durations.append((perf_counter() - started) * 1000.0)
            peak_allocated.append(
                float(torch.cuda.max_memory_allocated()) / (1024.0 * 1024.0)
            )
        finally:
            instance.close()  # type: ignore[attr-defined]
    return durations, peak_allocated


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--siglip-model", type=existing_directory, required=True)
    parser.add_argument("--qwen-model", type=existing_directory, required=True)
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    from src.adapters.xmodal import (
        QWEN_REVISION,
        SIGLIP_REVISION,
        QwenCrossModalReviewer,
        SiglipSimilarityBackend,
    )

    args = build_parser().parse_args(argv)
    if args.iterations < 1:
        raise ValueError("iterations must be positive")
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA_UNAVAILABLE")
    siglip_durations, siglip_memory = _measure_model_loads(
        lambda: SiglipSimilarityBackend(args.siglip_model),
        iterations=args.iterations,
    )
    qwen_durations, qwen_memory = _measure_model_loads(
        lambda: QwenCrossModalReviewer(args.qwen_model),
        iterations=args.iterations,
    )
    report = {
        "schema_version": "xmodal_cold_start_profile_v1",
        "scope": "model_snapshot_verification_and_load_only",
        "iterations": args.iterations,
        "device": torch.cuda.get_device_name(0),
        "python": platform.python_version(),
        "models": {
            "siglip": {
                "revision": SIGLIP_REVISION,
                "weight_files": _weight_file_references(args.siglip_model),
                "duration": summarize_measurements(siglip_durations),
                "peak_cuda_allocated_mib": summarize_measurements(siglip_memory),
            },
            "qwen": {
                "revision": QWEN_REVISION,
                "weight_files": _weight_file_references(args.qwen_model),
                "duration": summarize_measurements(qwen_durations),
                "peak_cuda_allocated_mib": summarize_measurements(qwen_memory),
            },
        },
        "limitations": [
            "只测量冻结快照校验与模型加载，不包含预处理、推理、生成或 Artifact 发布。",
            "peak_cuda_allocated_mib 是 PyTorch 分配峰值，不是进程总显存。",
        ],
    }
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(f"{output.suffix}.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
