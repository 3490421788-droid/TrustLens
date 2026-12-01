from pathlib import Path

import numpy as np

from src.claims import (
    ModelClaimPipeline,
    ReviewerDecision,
    build_result_fingerprint_payload,
    extract_claims,
    result_fingerprint_sha256,
)

KB_ROOT = Path(__file__).parents[3] / "data" / "kb"


class KeywordEmbeddingBackend:
    revision = "embedding-test"

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.ones((len(texts), 2), dtype=np.float32) / np.sqrt(2)


class KeywordRerankerBackend:
    revision = "reranker-test"

    def score(self, pairs: list[tuple[str, str]]) -> tuple[float, ...]:
        return tuple(0.5 for _ in pairs)


class RegulatoryReviewer:
    revision = "reviewer-test"

    def review(self, claim, candidates):
        return ReviewerDecision(
            status="not_found",
            evidence_scope="regulatory_context",
            selected_chunk_ids=(),
            reason="当前只有监管背景。",
        )


def _results():
    claims = extract_claims("连续使用7天，产品具有美白功效")
    pipeline = ModelClaimPipeline(
        KB_ROOT,
        KeywordEmbeddingBackend(),
        KeywordRerankerBackend(),
        RegulatoryReviewer(),
    )
    return pipeline.verify(claims)


def test_result_fingerprint_is_deterministic() -> None:
    payload = build_result_fingerprint_payload("a" * 64, _results())

    first = result_fingerprint_sha256(payload)
    second = result_fingerprint_sha256(payload)

    assert first == second
    assert len(first) == 64


def test_result_fingerprint_changes_with_business_result() -> None:
    results = _results()
    payload = build_result_fingerprint_payload("a" * 64, results)
    changed = results[0].model_copy(update={"failure_code": "CHANGED"})
    changed_payload = build_result_fingerprint_payload(
        "a" * 64, (changed, *results[1:])
    )

    assert result_fingerprint_sha256(payload) != result_fingerprint_sha256(
        changed_payload
    )


def test_result_fingerprint_excludes_runtime_metadata() -> None:
    payload = build_result_fingerprint_payload("a" * 64, _results())

    assert "created_at" not in payload
    assert "device" not in payload
    assert "elapsed_seconds" not in payload
    assert "peak_vram_mib" not in payload
