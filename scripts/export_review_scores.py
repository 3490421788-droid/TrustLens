"""Export provenance-checked review diagnostics and abstention receipts offline."""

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
from src.evaluation.review_score_export import export_review_score
from src.evaluation.review_thresholds import (
    ReviewScoreObservation,
    build_review_threshold_diagnostics,
)
from src.schemas import Case, Evidence, Run
from src.schemas.common import StrictModel


class ReviewExportBundle(StrictModel):
    assignment: ReviewScoreObservation
    case: Case
    run: Run
    evidence: tuple[Evidence, ...]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, action="append", required=True)
    parser.add_argument("--artifact-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    output, receipt = args.output.resolve(), args.receipt.resolve()
    if output == receipt or output.is_dir() or receipt.is_dir():
        raise ValueError("score and receipt outputs must be distinct files")
    protected = {path.resolve() for path in args.bundle}
    bundles = []
    hashes = []
    for path in args.bundle:
        with path.open("rb") as stream:
            raw = stream.read(64 * 1024 * 1024 + 1)
        if len(raw) > 64 * 1024 * 1024:
            raise ValueError("bundle exceeds 64 MiB")
        bundle = ReviewExportBundle.model_validate_json(raw.decode("utf-8-sig"))
        bundles.append(bundle)
        hashes.append(hashlib.sha256(raw).hexdigest())
        protected.update(
            (args.artifact_root / artifact.path).resolve()
            for item in bundle.evidence
            for artifact in item.provenance.artifacts
        )
    if output in protected or receipt in protected:
        raise ValueError("outputs must not overwrite bundle or Artifact inputs")
    exports = tuple(
        export_review_score(
            case=bundle.case,
            run=bundle.run,
            evidence=bundle.evidence,
            assignment=bundle.assignment,
            artifact_root=args.artifact_root,
        )
        for bundle in bundles
    )
    # Reuse duplicate/version/group-split guards; this does not freeze a threshold.
    build_review_threshold_diagnostics(tuple(item.observation for item in exports))
    score_bytes = (
        "\n".join(item.observation.model_dump_json() for item in exports) + "\n"
    ).encode()
    receipt_payload = {
        "schema_version": "review_score_export_receipt_1.0",
        "formal_metric_status": "blocked",
        "runtime_threshold_changed": False,
        "score_file_sha256": hashlib.sha256(score_bytes).hexdigest(),
        "records": [
            {
                "sample_id": item.observation.sample_id,
                "run_id": item.run_id,
                "evidence_id": item.evidence_id,
                "abstention_reasons": item.abstention_reasons,
                "version_verified": item.version_verified,
                "raw_artifact_sha256": item.raw_artifact_sha256,
                "bundle_sha256": bundle_hash,
            }
            for item, bundle_hash in zip(exports, hashes, strict=True)
        ],
    }
    claim = claim_publication((output, receipt), overwrite=args.overwrite)
    try:
        receipt_bytes = (
            json.dumps(receipt_payload, ensure_ascii=False, indent=2, allow_nan=False)
            + "\n"
        ).encode()
    except Exception:
        rollback_publication(claim)
        raise
    finalize_publication(
        claim,
        file_payloads={output: score_bytes, receipt: receipt_bytes},
        required_directories=(),
    )
    print(output)
    print(receipt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
