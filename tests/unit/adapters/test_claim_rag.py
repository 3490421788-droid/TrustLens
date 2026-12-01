from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from src.adapters import AdapterError, AdapterRunContext, ClaimRagAdapter
from src.claims import ModelClaimResult
from src.schemas import Case, Run, validate_evidence_context


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _case_and_run(tmp_path: Path, content: str) -> tuple[Case, Run]:
    image = tmp_path / "after.png"
    image.write_bytes(b"fixture image bytes")
    case = Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "case_claim_rag_001",
            "source_type": "fixture",
            "post": {
                "content": content,
                "images": [
                    {
                        "image_id": "img_after",
                        "path": "after.png",
                        "role": "after",
                        "sha256": _sha256(image.read_bytes()),
                    }
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "fixture",
                "product_name": "fixture",
                "ingested_at": "2026-09-11T20:00:00+08:00",
            },
        }
    )
    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": "run_claim_rag_001",
            "case_id": case.case_id,
            "status": "analyzing",
            "runtime_profile": "local_fallback",
            "created_at": "2026-09-11T20:00:00+08:00",
            "started_at": "2026-09-11T20:00:01+08:00",
            "finished_at": None,
            "duration_ms": None,
            "modules": [],
            "report_id": None,
            "failure_code": None,
        }
    )
    return case, run


class FakePipeline:
    def __init__(self, statuses: tuple[str, ...]) -> None:
        self.statuses = statuses
        self.calls = 0

    def verify(self, claims):
        self.calls += 1
        return tuple(
            ModelClaimResult(
                claim=claim,
                status=status,
                evidence_scope=(
                    "product_specific" if status != "not_found" else "none"
                ),
                reason=f"fixture {status}",
                retrieval_revision="bge-fixture",
                reranker_revision="reranker-fixture",
                reviewer_revision="qwen-fixture",
            )
            for claim, status in zip(claims, self.statuses)
        )


def _context(tmp_path: Path, run: Run) -> AdapterRunContext:
    return AdapterRunContext(
        run=run,
        case_root=tmp_path,
        output_root=tmp_path,
        evidence_id="EV_CLAIM_RAG_001",
        created_at=datetime.fromisoformat("2026-09-11T20:00:02+08:00"),
    )


def test_claim_rag_emits_traceable_aggregate_evidence(tmp_path: Path) -> None:
    case, run = _case_and_run(tmp_path, "连续使用7天即可淡纹。")
    pipeline = FakePipeline(("supported", "supported"))

    evidence = ClaimRagAdapter(pipeline, model_revision="fixture-revisions").analyze(
        case, _context(tmp_path, run)
    )[0]

    assert evidence.dimension == "claim_verification"
    assert evidence.relation.status.value == "supports"
    assert evidence.relation.claim_ids == ("claim_001", "claim_002")
    assert evidence.score.risk_score == 0.0
    assert evidence.localization.text_span.start == 0
    assert evidence.localization.text_span.end == len(case.post.content)
    assert evidence.provenance.input_sha256 == _sha256(
        case.post.content.encode("utf-8")
    )
    for artifact in evidence.provenance.artifacts:
        assert _sha256((tmp_path / artifact.path).read_bytes()) == artifact.sha256
    validate_evidence_context(case, run, [evidence])


def test_any_explicit_contradiction_maps_to_conflicting_evidence(
    tmp_path: Path,
) -> None:
    case, run = _case_and_run(tmp_path, "7天淡纹。")
    evidence = ClaimRagAdapter(
        FakePipeline(("supported", "contradicted")),
        model_revision="fixture-revisions",
    ).analyze(case, _context(tmp_path, run))[0]

    assert evidence.relation.status.value == "contradicts"
    raw = json.loads(
        (tmp_path / evidence.provenance.artifacts[0].path).read_text(encoding="utf-8")
    )
    assert [item["status"] for item in raw["results"]] == [
        "supported",
        "contradicted",
    ]


def test_not_found_and_no_claims_stay_insufficient(tmp_path: Path) -> None:
    case, run = _case_and_run(tmp_path, "分享普通包装照片。")
    pipeline = FakePipeline(())
    evidence = ClaimRagAdapter(pipeline, model_revision="fixture-revisions").analyze(
        case, _context(tmp_path, run)
    )[0]

    assert evidence.relation.status.value == "insufficient"
    assert evidence.relation.claim_ids == ()
    assert pipeline.calls == 0


def test_pipeline_result_mismatch_is_rejected_before_publication(
    tmp_path: Path,
) -> None:
    case, run = _case_and_run(tmp_path, "7天淡纹。")
    with pytest.raises(AdapterError, match="CLAIM_RAG_OUTPUT_INVALID"):
        ClaimRagAdapter(
            FakePipeline(("supported",)), model_revision="fixture-revisions"
        ).analyze(case, _context(tmp_path, run))

    assert not (tmp_path / "artifacts" / case.case_id).exists()
