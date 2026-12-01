"""Diagnose review score thresholds offline without changing Agent configuration."""

from __future__ import annotations

import argparse
import hashlib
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
from src.evaluation.review_thresholds import (
    ReviewScoreObservation,
    build_review_threshold_diagnostics,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", type=Path, required=True)
    parser.add_argument("--threshold", type=float, action="append")
    parser.add_argument("--max-validation-fpr", type=float, default=0.1)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    if (
        args.scores.resolve().is_relative_to(args.output.resolve())
        or args.output.is_dir()
    ):
        raise ValueError(
            "output must be a file and must not replace score input or its parent"
        )
    # Hash and parse the same bounded byte snapshot, not two live-file reads.
    with args.scores.open("rb") as stream:
        raw = stream.read(64 * 1024 * 1024 + 1)
    if len(raw) > 64 * 1024 * 1024:
        raise ValueError("score input exceeds 64 MiB")
    observations = []
    for number, line in enumerate(raw.decode("utf-8-sig").splitlines(), start=1):
        if line.strip():
            try:
                observations.append(ReviewScoreObservation.model_validate_json(line))
            except ValueError as error:
                raise ValueError(
                    f"invalid score observation on line {number}: {error}"
                ) from error
    report = build_review_threshold_diagnostics(
        tuple(observations),
        thresholds=tuple(args.threshold or (0.25, 0.5, 0.75)),
        max_validation_fpr=args.max_validation_fpr,
    )
    report["score_input_sha256"] = hashlib.sha256(raw).hexdigest()
    output = args.output.resolve()
    claim = claim_publication((output,), overwrite=args.overwrite)
    try:
        payload = (
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        ).encode()
    except Exception:
        rollback_publication(claim)
        raise
    finalize_publication(
        claim, file_payloads={output: payload}, required_directories=()
    )
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
