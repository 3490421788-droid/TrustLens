"""Run the formal MediaPipe pair Adapter for one Case and Run snapshot."""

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Emit one schema-valid MediaPipe before/after Evidence."
    )
    parser.add_argument("--case", type=existing_file, required=True)
    parser.add_argument("--run", type=existing_file, required=True)
    parser.add_argument(
        "--case-root",
        type=Path,
        required=True,
        help="Root used to resolve CaseImage.path values.",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        required=True,
        help="Root under which Evidence artifacts/ paths are written.",
    )
    parser.add_argument("--task-model", type=existing_file, required=True)
    parser.add_argument("--evidence-id", required=True)
    parser.add_argument("--claim-id", action="append", default=[])
    parser.add_argument("--created-at", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--failure-output", type=Path)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main() -> int:
    from src.adapters import (
        AdapterError,
        AdapterRunContext,
        MediaPipeFaceAdapter,
        MediaPipeFaceBackend,
    )
    from src.schemas import Case, Run

    args = build_parser().parse_args()
    case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
    run = Run.model_validate_json(args.run.read_text(encoding="utf-8"))
    created_at = datetime.fromisoformat(args.created_at)
    context = AdapterRunContext(
        run=run,
        case_root=args.case_root,
        output_root=args.output_root,
        evidence_id=args.evidence_id,
        created_at=created_at,
        claim_ids=tuple(args.claim_id),
        allow_artifact_overwrite=args.overwrite,
    )
    try:
        with MediaPipeFaceBackend(args.task_model) as backend:
            evidence = MediaPipeFaceAdapter(backend).analyze(case, context)[0]
    except AdapterError as exc:
        if args.failure_output is not None:
            args.failure_output.write_text(
                json.dumps({"code": exc.code}) + "\n", encoding="utf-8"
            )
        raise

    output = args.output.resolve()
    if output.exists() and not args.overwrite:
        raise FileExistsError(f"output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f".{output.name}.tmp")
    temporary.write_text(evidence.model_dump_json(indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
