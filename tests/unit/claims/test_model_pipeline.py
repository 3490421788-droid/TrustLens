from pathlib import Path

import numpy as np
import pytest

from src.claims import ModelClaimPipeline, ReviewerDecision, extract_claims

KB_ROOT = Path(__file__).parents[3] / "data" / "kb"


class KeywordEmbeddingBackend:
    revision = "embedding-test"

    def encode(self, texts: list[str]) -> np.ndarray:
        values = []
        for text in texts:
            vector = np.array([float("保湿" in text), 0.01], dtype=np.float32)
            values.append(vector / np.linalg.norm(vector))
        return np.stack(values)


class KeywordRerankerBackend:
    revision = "reranker-test"

    def score(self, pairs: list[tuple[str, str]]) -> tuple[float, ...]:
        return tuple(0.9 if "保湿" in candidate else 0.1 for _, candidate in pairs)


class FirstCandidateReviewer:
    revision = "reviewer-test"

    def review(self, claim, candidates):
        return ReviewerDecision(
            status="supported",
            evidence_scope="product_specific",
            selected_chunk_ids=(candidates[0].citation.chunk_id,),
            reason="候选原文包含该功效宣称的监管依据。",
        )


def test_model_pipeline_rejects_regulatory_supported_verdict() -> None:
    claim = extract_claims("产品具有保湿功效")[0]
    pipeline = ModelClaimPipeline(
        KB_ROOT,
        KeywordEmbeddingBackend(),
        KeywordRerankerBackend(),
        FirstCandidateReviewer(),
    )

    result = pipeline.verify((claim,))[0]

    assert result.status == "not_found"
    assert result.evidence_scope == "regulatory_context"
    assert result.citations == ()
    assert result.fallback_used is True
    assert result.failure_code == "QWEN_EVIDENCE_SCOPE_MISMATCH"


def test_model_pipeline_rejects_regulatory_contradicted_verdict() -> None:
    claim = extract_claims("产品具有保湿功效")[0]

    class ContradictingReviewer:
        revision = "reviewer-test"

        def review(self, claim, candidates):
            return ReviewerDecision(
                status="contradicted",
                evidence_scope="product_specific",
                selected_chunk_ids=(candidates[0].citation.chunk_id,),
                reason="候选原文明示相反结论。",
            )

    pipeline = ModelClaimPipeline(
        KB_ROOT,
        KeywordEmbeddingBackend(),
        KeywordRerankerBackend(),
        ContradictingReviewer(),
    )

    result = pipeline.verify((claim,))[0]

    assert result.status == "not_found"
    assert result.evidence_scope == "regulatory_context"
    assert result.citations == ()
    assert result.fallback_used is True
    assert result.failure_code == "QWEN_EVIDENCE_SCOPE_MISMATCH"


def test_model_pipeline_accepts_only_brand_first_party_citation() -> None:
    claim = extract_claims("产品具有保湿功效")[0]
    pipeline = ModelClaimPipeline(
        KB_ROOT,
        KeywordEmbeddingBackend(),
        KeywordRerankerBackend(),
        FirstCandidateReviewer(),
    )
    pipeline.offline_verifier.sources = {
        document_id: source.model_copy(update={"source_type": "brand_first_party"})
        for document_id, source in pipeline.offline_verifier.sources.items()
    }

    result = pipeline.verify((claim,))[0]

    assert result.status == "supported"
    assert result.evidence_scope == "product_specific"
    assert len(result.citations) == 1
    assert result.fallback_used is False


def test_model_pipeline_falls_back_on_invalid_reviewer_output() -> None:
    claim = extract_claims("产品具有保湿功效")[0]

    class HallucinatingReviewer:
        revision = "hallucinating"

        def review(self, claim, candidates):
            raise ValueError("QWEN_UNKNOWN_CHUNK_ID")

    pipeline = ModelClaimPipeline(
        KB_ROOT,
        KeywordEmbeddingBackend(),
        KeywordRerankerBackend(),
        HallucinatingReviewer(),
    )

    result = pipeline.verify((claim,))[0]

    assert result.fallback_used is True
    assert result.failure_code == "QWEN_UNKNOWN_CHUNK_ID"
    assert result.status == "not_found"
    assert result.evidence_scope == "regulatory_context"
    assert result.citations == ()


def test_model_pipeline_falls_back_when_embedding_fails() -> None:
    claim = extract_claims("产品具有保湿功效")[0]

    class BrokenEmbeddingBackend:
        revision = "broken-embedding"

        def encode(self, texts: list[str]) -> np.ndarray:
            raise RuntimeError("MODEL_UNAVAILABLE")

    pipeline = ModelClaimPipeline(
        KB_ROOT,
        BrokenEmbeddingBackend(),
        KeywordRerankerBackend(),
        FirstCandidateReviewer(),
    )

    result = pipeline.verify((claim,))[0]

    assert result.fallback_used is True
    assert result.failure_code == "MODEL_UNAVAILABLE"
    assert result.status == "not_found"


@pytest.mark.parametrize(
    ("module", "failure_code"),
    [
        ("sentence_transformers", "SENTENCE_TRANSFORMERS_DEPENDENCY_MISSING"),
        ("transformers", "TRANSFORMERS_DEPENDENCY_MISSING"),
        ("bitsandbytes", "BITSANDBYTES_DEPENDENCY_MISSING"),
    ],
)
def test_model_pipeline_falls_back_when_dependency_is_missing(
    module: str, failure_code: str
) -> None:
    claim = extract_claims("产品具有保湿功效")[0]

    class MissingDependencyBackend:
        revision = "missing-dependency"

        def encode(self, texts: list[str]) -> np.ndarray:
            raise ModuleNotFoundError(name=module)

    pipeline = ModelClaimPipeline(
        KB_ROOT,
        MissingDependencyBackend(),
        KeywordRerankerBackend(),
        FirstCandidateReviewer(),
    )

    result = pipeline.verify((claim,))[0]

    assert result.status == "not_found"
    assert result.citations == ()
    assert result.fallback_used is True
    assert result.failure_code == failure_code
