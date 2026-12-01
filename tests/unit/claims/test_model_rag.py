import json
from pathlib import Path

import numpy as np
import pytest

from src.claims import DenseClaimRetriever, extract_claims, rerank_candidates
from src.claims.model_rag import (
    BGE_M3_REVISION,
    BGE_M3_SHA256,
    RERANKER_REVISION,
    RERANKER_SHA256,
)
from src.claims.model_snapshot import verify_model_snapshot
from src.claims.qwen_review import QWEN_REVISION, QWEN_SHARDS

KB_ROOT = Path(__file__).parents[3] / "data" / "kb"


class KeywordEmbeddingBackend:
    revision = "keyword-embedding-test"

    def encode(self, texts: list[str]) -> np.ndarray:
        embeddings = []
        for text in texts:
            vector = np.array(
                [
                    float("保湿" in text),
                    float("生产" in text),
                    0.01,
                ],
                dtype=np.float32,
            )
            embeddings.append(vector / np.linalg.norm(vector))
        return np.stack(embeddings)


class KeywordRerankerBackend:
    revision = "keyword-reranker-test"

    def score(self, pairs: list[tuple[str, str]]) -> tuple[float, ...]:
        return tuple(0.9 if "保湿" in candidate else 0.1 for _, candidate in pairs)


def test_dense_retrieval_and_reranking_keep_traceable_chunks() -> None:
    claim = extract_claims("产品具有保湿功效")[0]
    retriever = DenseClaimRetriever(KB_ROOT, KeywordEmbeddingBackend())

    dense_candidates = retriever.retrieve(claim, limit=20)
    reranked = rerank_candidates(
        claim, dense_candidates, KeywordRerankerBackend(), limit=3
    )

    assert len(reranked) == 3
    assert all(candidate.rerank_score == 0.9 for candidate in reranked)
    assert all("保湿" in candidate.citation.text for candidate in reranked)
    assert all(candidate.citation.source_url for candidate in reranked)
    assert all(len(candidate.citation.source_sha256) == 64 for candidate in reranked)


def test_retriever_rejects_invalid_limit() -> None:
    claim = extract_claims("产品具有保湿功效")[0]
    retriever = DenseClaimRetriever(KB_ROOT, KeywordEmbeddingBackend())

    with pytest.raises(ValueError, match="RETRIEVAL_LIMIT_INVALID"):
        retriever.retrieve(claim, limit=0)


def test_reranker_rejects_score_count_mismatch() -> None:
    claim = extract_claims("产品具有保湿功效")[0]
    retriever = DenseClaimRetriever(KB_ROOT, KeywordEmbeddingBackend())
    candidates = retriever.retrieve(claim, limit=2)

    class BrokenReranker:
        revision = "broken"

        def score(self, pairs: list[tuple[str, str]]) -> tuple[float, ...]:
            return ()

    with pytest.raises(ValueError, match="RERANK_SCORE_COUNT_MISMATCH"):
        rerank_candidates(claim, candidates, BrokenReranker())


def _write_test_lock(lock_path: Path, expected: bytes) -> None:
    import hashlib

    lock_path.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "name": "bge-m3",
                        "revision": BGE_M3_REVISION,
                        "files": [
                            {
                                "path": "config.json",
                                "bytes": len(expected),
                                "sha256": hashlib.sha256(expected).hexdigest(),
                            }
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


def test_model_snapshot_rejects_tampered_support_file(tmp_path: Path) -> None:
    model_path = tmp_path / "bge-m3"
    model_path.mkdir()
    (model_path / "config.json").write_bytes(b"tampered")
    lock_path = tmp_path / "lock.json"
    _write_test_lock(lock_path, b"original")

    with pytest.raises(ValueError, match="BGE_MODEL_HASH_MISMATCH"):
        verify_model_snapshot(model_path, "bge-m3", lock_path=lock_path)


def test_model_snapshot_rejects_missing_or_extra_file(tmp_path: Path) -> None:
    model_path = tmp_path / "bge-m3"
    model_path.mkdir()
    lock_path = tmp_path / "lock.json"
    _write_test_lock(lock_path, b"original")

    with pytest.raises(ValueError, match="BGE_MODEL_MISSING"):
        verify_model_snapshot(model_path, "bge-m3", lock_path=lock_path)

    (model_path / "config.json").write_bytes(b"original")
    (model_path / "injected.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="BGE_MODEL_FILE_SET_MISMATCH"):
        verify_model_snapshot(model_path, "bge-m3", lock_path=lock_path)


def test_model_lock_matches_adapter_constants() -> None:
    lock = json.loads(
        (
            Path(__file__).parents[3] / "models" / "member-a-rag-models.lock.json"
        ).read_text(encoding="utf-8")
    )
    models = {model["name"]: model for model in lock["models"]}

    assert models["bge-m3"]["revision"] == BGE_M3_REVISION
    bge_files = {item["path"]: item for item in models["bge-m3"]["files"]}
    assert bge_files["pytorch_model.bin"]["sha256"] == BGE_M3_SHA256
    assert models["bge-reranker-v2-m3"]["revision"] == RERANKER_REVISION
    reranker_files = {
        item["path"]: item for item in models["bge-reranker-v2-m3"]["files"]
    }
    assert reranker_files["model.safetensors"]["sha256"] == RERANKER_SHA256
    assert models["qwen3.5-4b"]["revision"] == QWEN_REVISION
    assert {
        item["path"]: (item["bytes"], item["sha256"])
        for item in models["qwen3.5-4b"]["files"]
        if item["path"] in QWEN_SHARDS
    } == QWEN_SHARDS
