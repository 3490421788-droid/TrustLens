"""Run the formal CO-SPY ProGAN fusion Adapter for one Case image."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=existing_file, required=True)
    parser.add_argument("--run", type=existing_file, required=True)
    parser.add_argument("--case-root", type=existing_directory, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--python-executable", type=existing_file, required=True)
    parser.add_argument(
        "--worker-script",
        type=existing_file,
        default=PROJECT_ROOT / "scripts" / "co_spy_worker.py",
    )
    parser.add_argument("--source-root", type=existing_directory, required=True)
    parser.add_argument("--semantic-weights", type=existing_file, required=True)
    parser.add_argument("--artifact-weights", type=existing_file, required=True)
    parser.add_argument("--fusion-weights", type=existing_file, required=True)
    parser.add_argument("--clip-model-root", type=existing_directory, required=True)
    parser.add_argument("--target-image-id", required=True)
    parser.add_argument("--evidence-id", required=True)
    parser.add_argument("--claim-id", action="append", default=[])
    parser.add_argument("--created-at", required=True)
    parser.add_argument("--timeout-seconds", type=float, default=240.0)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runtime-output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main() -> int:
    from src.adapters import (
        AdapterRunContext,
        CoSpyAdapter,
        CoSpySubprocessBackend,
    )
    from src.adapters.publication import (
        claim_publication,
        finalize_publication,
        rollback_publication,
    )
    from src.schemas import Case, Run

    args = build_parser().parse_args()
    output = args.output.resolve()
    runtime_output = (
        args.runtime_output.resolve() if args.runtime_output is not None else None
    )
    case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
    run = Run.model_validate_json(args.run.read_text(encoding="utf-8"))
    context = AdapterRunContext(
        run=run,
        case_root=args.case_root,
        output_root=args.output_root,
        evidence_id=args.evidence_id,
        created_at=datetime.fromisoformat(args.created_at),
        claim_ids=tuple(args.claim_id),
        allow_artifact_overwrite=False,
    )
    artifact_directory = context.resolved_output_root / Path(
        *context.artifact_directory(case.case_id).parts
    )
    destinations = (
        output,
        *((runtime_output,) if runtime_output is not None else ()),
        artifact_directory,
    )
    claim = claim_publication(destinations, overwrite=args.overwrite)
    try:
        backend = CoSpySubprocessBackend(
            python_executable=args.python_executable,
            worker_script=args.worker_script,
            source_root=args.source_root,
            semantic_weights=args.semantic_weights,
            artifact_weights=args.artifact_weights,
            fusion_weights=args.fusion_weights,
            clip_model_root=args.clip_model_root,
            timeout_seconds=args.timeout_seconds,
        )
        evidence = CoSpyAdapter(backend, args.target_image_id).analyze(case, context)[0]
        payloads = {output: (evidence.model_dump_json(indent=2) + "\n").encode("utf-8")}
        if runtime_output is not None:
            payloads[runtime_output] = (
                json.dumps(
                    backend.health_check(), ensure_ascii=False, indent=2, sort_keys=True
                )
                + "\n"
            ).encode("utf-8")
    except Exception:
        rollback_publication(claim)
        raise
    finalize_publication(
        claim, file_payloads=payloads, required_directories=(artifact_directory,)
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
