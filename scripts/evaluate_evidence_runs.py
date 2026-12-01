"""Evaluate saved TrustLens runs and state which formal metrics are ready."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.adapters.publication import (
    claim_publication,
    finalize_publication,
    rollback_publication,
)
from src.evaluation import build_evaluation_report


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
    parser.add_argument("--manifest", type=existing_file, required=True)
    parser.add_argument("--ground-truth", type=existing_file)
    parser.add_argument("--dataset-root", type=existing_directory, required=True)
    parser.add_argument(
        "--snapshot", type=existing_file, action="append", required=True
    )
    parser.add_argument("--artifact-root", type=existing_directory, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    output = args.output.resolve()
    claim = claim_publication((output,), overwrite=args.overwrite)
    try:
        report = build_evaluation_report(
            manifest_path=args.manifest,
            dataset_root=args.dataset_root,
            snapshot_paths=tuple(args.snapshot),
            artifact_root=args.artifact_root,
            ground_truth_path=args.ground_truth,
        )
        payload = (
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode("utf-8")
    except Exception:
        rollback_publication(claim)
        raise
    finalize_publication(
        claim,
        file_payloads={output: payload},
        required_directories=(),
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
