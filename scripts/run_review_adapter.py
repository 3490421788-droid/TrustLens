"""Run the formal review-forensics Adapter for one Case."""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def existing_file(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"file does not exist: {path}")
    return path


def existing_directory(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_dir():
        raise argparse.ArgumentTypeError(f"directory does not exist: {path}")
    return path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Emit one schema-valid review-forensics Evidence snapshot."
    )
    parser.add_argument("--case", type=existing_file, required=True)
    parser.add_argument("--run", type=existing_file, required=True)
    parser.add_argument("--case-root", type=existing_directory, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--model-dir", type=existing_directory, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--evidence-id", required=True)
    parser.add_argument("--created-at", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--metrics-output",
        type=Path,
        help="Optional sidecar for wall time and CUDA peak allocated memory.",
    )
    parser.add_argument("--overwrite", action="store_true")
    return parser


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def main() -> int:
    from src.adapters import AdapterRunContext, ReviewForensicsAdapter
    from src.claims import SentenceTransformerBGEBackend
    from src.review_forensics import HDBSCANClusterBackend, ReviewForensicsAnalyzer
    from src.schemas import Case, Run

    args = build_parser().parse_args()
    output = args.output.resolve()
    if output.exists() and not args.overwrite:
        raise FileExistsError(f"output already exists: {output}")
    metrics_output = args.metrics_output.resolve() if args.metrics_output else None
    if metrics_output and metrics_output.exists() and not args.overwrite:
        raise FileExistsError(f"metrics output already exists: {metrics_output}")
    case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
    run = Run.model_validate_json(args.run.read_text(encoding="utf-8"))
    context = AdapterRunContext(
        run=run,
        case_root=args.case_root,
        output_root=args.output_root,
        evidence_id=args.evidence_id,
        created_at=datetime.fromisoformat(args.created_at),
        allow_artifact_overwrite=args.overwrite,
    )
    backend = SentenceTransformerBGEBackend(args.model_dir, device=args.device)
    adapter = ReviewForensicsAdapter(
        ReviewForensicsAnalyzer(backend, HDBSCANClusterBackend())
    )
    torch_module = None
    gpu_name = None
    if metrics_output is not None and args.device == "cuda":
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA_METRICS_UNAVAILABLE")
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        torch_module = torch
        gpu_name = torch.cuda.get_device_name()

    started = time.perf_counter()
    succeeded = False
    failure_type = None
    try:
        evidence = adapter.analyze(case, context)[0]
        succeeded = True
    except Exception as error:
        failure_type = type(error).__name__
        raise
    finally:
        duration_ms = (time.perf_counter() - started) * 1000.0
        peak_allocated_memory_mib = None
        if torch_module is not None:
            torch_module.cuda.synchronize()
            peak_allocated_memory_mib = torch_module.cuda.max_memory_allocated() / (
                1024 * 1024
            )
        adapter.close()
        if metrics_output is not None:
            _write_json(
                metrics_output,
                {
                    "schema_version": "review_stress_metrics_v1",
                    "report_type": "single_machine_review_adapter_measurement",
                    "recorded_at": datetime.now(timezone.utc).isoformat(
                        timespec="seconds"
                    ),
                    "run_id": run.run_id,
                    "case_id": case.case_id,
                    "comment_count": len(case.comments),
                    "device": args.device,
                    "gpu_name": gpu_name,
                    "duration_ms": round(duration_ms, 3),
                    "peak_allocated_memory_mib": (
                        round(peak_allocated_memory_mib, 3)
                        if peak_allocated_memory_mib is not None
                        else None
                    ),
                    "succeeded": succeeded,
                    "failure_type": failure_type,
                    "python": platform.python_version(),
                    "measurement_warning": (
                        "Single-machine observation; not a P50/P95 or accuracy claim."
                    ),
                },
            )

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f".{output.name}.tmp")
    temporary.write_text(evidence.model_dump_json(indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
