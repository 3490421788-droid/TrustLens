"""Run the formal BGE/Qwen claim-verification Adapter for one Case and Run."""

from __future__ import annotations

import argparse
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
    parser = argparse.ArgumentParser(
        description="Emit one schema-valid BGE/Qwen claim-verification Evidence."
    )
    parser.add_argument("--case", type=existing_file, required=True)
    parser.add_argument("--run", type=existing_file, required=True)
    parser.add_argument("--case-root", type=existing_directory, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--kb-root", type=existing_directory, required=True)
    parser.add_argument("--model-root", type=existing_directory, required=True)
    parser.add_argument("--evidence-id", required=True)
    parser.add_argument("--created-at", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    from src.adapters import AdapterRunContext, ClaimRagAdapter
    from src.adapters.publication import (
        claim_publication,
        finalize_publication,
        rollback_publication,
    )
    from src.claims import (
        CrossEncoderRerankerBackend,
        ModelClaimPipeline,
        QwenEvidenceReviewer,
        SentenceTransformerBGEBackend,
    )
    from src.claims.model_rag import BGE_M3_REVISION, RERANKER_REVISION
    from src.claims.qwen_review import QWEN_REVISION
    from src.schemas import Case, Run

    args = build_parser().parse_args(argv)
    case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
    run = Run.model_validate_json(args.run.read_text(encoding="utf-8"))
    context = AdapterRunContext(
        run=run,
        case_root=args.case_root,
        output_root=args.output_root,
        evidence_id=args.evidence_id,
        created_at=datetime.fromisoformat(args.created_at),
        allow_artifact_overwrite=False,
    )
    output = args.output.resolve()
    artifact_relative = context.artifact_directory(case.case_id)
    artifact_directory = (
        context.resolved_output_root / Path(*artifact_relative.parts)
    ).resolve()
    claim = claim_publication((output, artifact_directory), overwrite=args.overwrite)
    pipeline = ModelClaimPipeline(
        args.kb_root,
        SentenceTransformerBGEBackend(args.model_root / "bge-m3"),
        CrossEncoderRerankerBackend(args.model_root / "bge-reranker-v2-m3"),
        QwenEvidenceReviewer(args.model_root / "qwen3.5-4b"),
    )
    revision = (
        f"bge={BGE_M3_REVISION};reranker={RERANKER_REVISION};qwen={QWEN_REVISION}"
    )
    try:
        evidence = ClaimRagAdapter(pipeline, model_revision=revision).analyze(
            case, context
        )[0]
    except Exception:
        rollback_publication(claim)
        raise
    finalize_publication(
        claim,
        file_payloads={
            output: (evidence.model_dump_json(indent=2) + "\n").encode("utf-8")
        },
        required_directories=(artifact_directory,),
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
