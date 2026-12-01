"""Run the formal PP-OCRv6 Adapter for one Case image."""

from __future__ import annotations

import argparse
import json
import os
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
        description="Emit one schema-valid PP-OCRv6 Evidence snapshot."
    )
    parser.add_argument("--case", type=existing_file, required=True)
    parser.add_argument("--run", type=existing_file, required=True)
    parser.add_argument("--case-root", type=existing_directory, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--target-image-id", required=True)
    parser.add_argument("--detection-model-dir", type=existing_directory, required=True)
    parser.add_argument(
        "--recognition-model-dir", type=existing_directory, required=True
    )
    parser.add_argument("--evidence-id", required=True)
    parser.add_argument("--claim-id", action="append", default=[])
    parser.add_argument("--created-at", required=True)
    parser.add_argument("--corrections", type=existing_file)
    parser.add_argument("--confidence-threshold", type=float, default=0.8)
    parser.add_argument("--max-side-length", type=int, default=2048)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def _load_corrections(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in payload.items()
    ):
        raise ValueError("corrections must be a JSON object of token ID to text")
    return payload


def main() -> int:
    from src.adapters import (
        AdapterRunContext,
        PaddleOCRBackend,
        PPOCRAdapter,
    )
    from src.schemas import Case, Run

    args = build_parser().parse_args()
    output = args.output.resolve()
    if output.exists() and not args.overwrite:
        raise FileExistsError(f"output already exists: {output}")
    case = Case.model_validate_json(args.case.read_text(encoding="utf-8"))
    run = Run.model_validate_json(args.run.read_text(encoding="utf-8"))
    context = AdapterRunContext(
        run=run,
        case_root=args.case_root,
        output_root=args.output_root,
        evidence_id=args.evidence_id,
        created_at=datetime.fromisoformat(args.created_at),
        claim_ids=tuple(args.claim_id),
        allow_artifact_overwrite=args.overwrite,
    )
    corrections = _load_corrections(args.corrections)

    # 直接调用环境解释器时 Conda 环境变量不会自动注入，缓存仅在本进程内设置。
    os.environ.setdefault(
        "PADDLE_PDX_CACHE_HOME",
        str(args.detection_model_dir.parents[1]),
    )
    with PaddleOCRBackend(
        detection_model_dir=args.detection_model_dir,
        recognition_model_dir=args.recognition_model_dir,
    ) as backend:
        evidence = PPOCRAdapter(
            backend,
            confidence_threshold=args.confidence_threshold,
            max_side_length=args.max_side_length,
        ).analyze(
            case,
            context,
            target_image_id=args.target_image_id,
            corrections=corrections,
        )[0]

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(f".{output.name}.tmp")
    temporary.write_text(evidence.model_dump_json(indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
