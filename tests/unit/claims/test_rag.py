import json
from pathlib import Path

import pytest

from src.claims import OfflineClaimVerifier, extract_claims

KB_ROOT = Path(__file__).parents[3] / "data" / "kb"


def test_extract_claims_keeps_spans_and_kinds() -> None:
    claims = extract_claims("连续使用7天，细纹全部消失，肌肤保湿修护")
    assert [claim.text for claim in claims] == ["天", "全部", "保湿", "修护"]
    assert claims[0].kind == "time"
    assert claims[0].context_text == "连续使用7天"
    assert claims[1].context_text == "细纹全部消失"
    assert claims[2].context_text == "肌肤保湿修护"
    assert all(claim.char_end > claim.char_start for claim in claims)
    assert all(claim.context_end > claim.context_start for claim in claims)


def test_supported_result_contains_traceable_citation() -> None:
    verifier = OfflineClaimVerifier(KB_ROOT)
    claim = extract_claims("产品保湿")[0]
    result = verifier.verify(claim)
    assert result.status == "supported"
    assert result.citations
    assert result.citations[0].source_url
    assert len(result.citations[0].source_sha256) == 64


def test_not_found_is_not_a_false_verdict() -> None:
    verifier = OfflineClaimVerifier(KB_ROOT)
    claim = extract_claims("一夜变年轻")[0]
    result = verifier.verify(claim)
    assert result.status == "not_found"
    assert "不等于宣称为假" in result.reason


def test_verifier_rejects_tampered_snapshot(monkeypatch) -> None:
    monkeypatch.setattr("src.claims.rag.sha256_file", lambda _path: "f" * 64)
    with pytest.raises(ValueError, match="SOURCE_HASH_MISMATCH"):
        OfflineClaimVerifier(KB_ROOT)


def test_verifier_rejects_tampered_chunk_text(monkeypatch) -> None:
    original_read_text = Path.read_text

    def tampered_read_text(path: Path, *args, **kwargs):
        value = original_read_text(path, *args, **kwargs)
        if path.name == "chunks.jsonl":
            return value.replace("化妆品分类规则和分类目录", "伪造分类证明", 1)
        return value

    monkeypatch.setattr(Path, "read_text", tampered_read_text)
    with pytest.raises(ValueError, match="CHUNK_TEXT_MISMATCH"):
        OfflineClaimVerifier(KB_ROOT)


def test_verifier_rejects_duplicate_source_id(monkeypatch) -> None:
    original_read_text = Path.read_text

    def duplicated_catalog(path: Path, *args, **kwargs):
        value = original_read_text(path, *args, **kwargs)
        if path.name == "source_catalog.jsonl":
            first = value.splitlines()[0]
            return f"{value}{first}\n"
        return value

    monkeypatch.setattr(Path, "read_text", duplicated_catalog)
    with pytest.raises(ValueError, match="DUPLICATE_SOURCE_ID"):
        OfflineClaimVerifier(KB_ROOT)


def test_verifier_rejects_extra_valid_substring_chunk(monkeypatch) -> None:
    original_read_text = Path.read_text

    def extra_chunk(path: Path, *args, **kwargs):
        value = original_read_text(path, *args, **kwargs)
        if path.name == "chunks.jsonl":
            first = json.loads(value.splitlines()[0])
            first["chunk_id"] = "brand-product-page-chunk-999"
            return f"{value}{json.dumps(first, ensure_ascii=False)}\n"
        return value

    monkeypatch.setattr(Path, "read_text", extra_chunk)
    with pytest.raises(ValueError, match="CHUNK_INDEX_MISMATCH"):
        OfflineClaimVerifier(KB_ROOT)
