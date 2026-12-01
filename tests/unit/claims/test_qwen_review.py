from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src.claims.model_rag import RankedCandidate
from src.claims.qwen_review import QwenEvidenceReviewer, parse_qwen_decision
from src.claims.rag import ClaimCitation, extract_claims


def test_qwen_decision_accepts_only_allowed_chunk_ids() -> None:
    decision = parse_qwen_decision(
        '{"status":"supported","evidence_scope":"product_specific","selected_chunk_ids":["chunk-001"],"reason":"原文支持。"}',
        {"chunk-001"},
    )

    assert decision.status == "supported"
    assert decision.selected_chunk_ids == ("chunk-001",)


def test_qwen_decision_rejects_unknown_chunk_id() -> None:
    with pytest.raises(ValueError, match="QWEN_UNKNOWN_CHUNK_ID"):
        parse_qwen_decision(
            '{"status":"supported","evidence_scope":"product_specific","selected_chunk_ids":["invented"],"reason":"原文支持。"}',
            {"chunk-001"},
        )


def test_qwen_not_found_requires_zero_citations() -> None:
    with pytest.raises(ValueError, match="NOT_FOUND_MUST_HAVE_ZERO_CITATIONS"):
        parse_qwen_decision(
            '{"status":"not_found","evidence_scope":"regulatory_context","selected_chunk_ids":["chunk-001"],"reason":"不足。"}',
            {"chunk-001"},
        )


def test_regulatory_context_cannot_become_supported() -> None:
    with pytest.raises(ValueError, match="VERDICT_REQUIRES_PRODUCT_SPECIFIC_EVIDENCE"):
        parse_qwen_decision(
            '{"status":"supported","evidence_scope":"regulatory_context","selected_chunk_ids":["chunk-001"],"reason":"仅有监管规则。"}',
            {"chunk-001"},
        )


def test_qwen_reviewer_rejects_missing_weights(tmp_path: Path) -> None:
    reviewer = QwenEvidenceReviewer(tmp_path)
    with pytest.raises(ValueError, match="QWEN_MODEL_MISSING"):
        reviewer.verify_weights()


@pytest.mark.parametrize(
    "decoded",
    [
        '{"status":"not_found","evidence_scope":"none","selected_chunk_ids":[],"reason":"不足"}',
        ["unexpected batch decode"],
    ],
)
def test_qwen_review_checks_single_text_decode(tmp_path: Path, decoded) -> None:
    reviewer = QwenEvidenceReviewer(tmp_path, device="cpu")
    model, tokenizer = Mock(), Mock()
    model.generate.return_value = Mock()
    model.generate.return_value.__getitem__ = Mock(return_value=[1])
    tokenizer.return_value.to.return_value = {
        "input_ids": SimpleNamespace(shape=(1, 2))
    }
    tokenizer.decode.return_value = decoded
    reviewer._model = model
    reviewer._tokenizer = tokenizer
    candidate = RankedCandidate(
        citation=ClaimCitation(
            document_id="doc",
            chunk_id="chunk-001",
            text="公开监管参考",
            source_url="https://example.invalid/reference",
            source_sha256="0" * 64,
            char_start=0,
            char_end=6,
        ),
        dense_score=0.5,
    )
    claim = extract_claims("产品具有保湿功效")[0]
    if isinstance(decoded, str):
        assert reviewer.review(claim, (candidate,)).status == "not_found"
    else:
        with pytest.raises(TypeError, match="QWEN_OUTPUT_NOT_TEXT"):
            reviewer.review(claim, (candidate,))
    model.generate.assert_called_once()
