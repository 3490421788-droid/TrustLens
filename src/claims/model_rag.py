"""Model-backed retrieval and reranking over the frozen KB snapshot."""

from __future__ import annotations

import gc
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from .model_snapshot import verify_model_snapshot
from .rag import Claim, ClaimCitation, OfflineClaimVerifier

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder, SentenceTransformer
    from sentence_transformers.base.modality_types import PairInput

BGE_M3_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
BGE_M3_SHA256 = "b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38"
RERANKER_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
RERANKER_SHA256 = "d9e3e081faff1eefb84019509b2f5558fd74c1a05a2c7db22f74174fcedb5286"


class EmbeddingBackend(Protocol):
    revision: str

    def encode(self, texts: list[str]) -> np.ndarray: ...


class RerankerBackend(Protocol):
    revision: str

    def score(self, pairs: list[tuple[str, str]]) -> tuple[float, ...]: ...


class RankedCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    citation: ClaimCitation
    dense_score: float = Field(ge=-1.0, le=1.0)
    rerank_score: float | None = Field(default=None, ge=0.0, le=1.0)


def claim_query(claim: Claim) -> str:
    return (
        f"化妆品宣称核验：{claim.context_text}；"
        f"命中词：{claim.text}；宣称类型：{claim.kind}"
    )


class SentenceTransformerBGEBackend:
    revision = BGE_M3_REVISION

    def __init__(self, model_path: Path, device: str = "cuda"):
        self.model_path = model_path
        self.device = device
        self._model: SentenceTransformer | None = None

    def encode(self, texts: list[str]) -> np.ndarray:
        if self._model is None:
            verify_model_snapshot(
                self.model_path, "bge-m3", expected_revision=self.revision
            )
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(
                str(self.model_path), device=self.device, local_files_only=True
            )
        embeddings = self._model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(embeddings, dtype=np.float32)

    def close(self) -> None:
        self._model = None
        gc.collect()
        if self.device.startswith("cuda"):
            import torch

            torch.cuda.empty_cache()


class CrossEncoderRerankerBackend:
    revision = RERANKER_REVISION

    def __init__(self, model_path: Path, device: str = "cuda"):
        self.model_path = model_path
        self.device = device
        self._model: CrossEncoder | None = None

    def score(self, pairs: list[tuple[str, str]]) -> tuple[float, ...]:
        if self._model is None:
            verify_model_snapshot(
                self.model_path,
                "bge-reranker-v2-m3",
                expected_revision=self.revision,
            )
            import torch
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(
                str(self.model_path),
                device=self.device,
                local_files_only=True,
                activation_fn=torch.nn.Sigmoid(),
            )
        # Widen a new batch, not the caller's invariant list of text pairs.
        inputs: list[PairInput] = list(pairs)
        scores = self._model.predict(inputs, show_progress_bar=False)
        return tuple(float(score) for score in scores)

    def close(self) -> None:
        self._model = None
        gc.collect()
        if self.device.startswith("cuda"):
            import torch

            torch.cuda.empty_cache()


class DenseClaimRetriever:
    def __init__(self, kb_root: Path, backend: EmbeddingBackend):
        self.verifier = OfflineClaimVerifier(kb_root)
        self.backend = backend
        self.chunk_embeddings = backend.encode(
            [chunk.text for chunk in self.verifier.chunks]
        )
        if self.chunk_embeddings.shape[0] != len(self.verifier.chunks):
            raise ValueError("EMBEDDING_COUNT_MISMATCH")

    def retrieve(self, claim: Claim, limit: int = 20) -> tuple[RankedCandidate, ...]:
        if limit < 1:
            raise ValueError("RETRIEVAL_LIMIT_INVALID")
        query_embedding = self.backend.encode([claim_query(claim)])[0]
        scores = self.chunk_embeddings @ query_embedding
        ranked_indexes = sorted(
            range(len(self.verifier.chunks)),
            key=lambda index: (
                -float(scores[index]),
                self.verifier.chunks[index].chunk_id,
            ),
        )[:limit]
        return tuple(
            RankedCandidate(
                citation=self._citation_for(index),
                dense_score=max(-1.0, min(1.0, float(scores[index]))),
            )
            for index in ranked_indexes
        )

    def _citation_for(self, index: int) -> ClaimCitation:
        chunk = self.verifier.chunks[index]
        source = self.verifier.sources[chunk.document_id]
        return ClaimCitation(
            document_id=chunk.document_id,
            chunk_id=chunk.chunk_id,
            text=chunk.text,
            source_url=source.source_url,
            source_sha256=chunk.source_sha256,
            char_start=chunk.char_start,
            char_end=chunk.char_end,
        )


def rerank_candidates(
    claim: Claim,
    candidates: tuple[RankedCandidate, ...],
    backend: RerankerBackend,
    limit: int = 5,
) -> tuple[RankedCandidate, ...]:
    if limit < 1:
        raise ValueError("RERANK_LIMIT_INVALID")
    if not candidates:
        return ()
    query = claim_query(claim)
    scores = backend.score(
        [(query, candidate.citation.text) for candidate in candidates]
    )
    if len(scores) != len(candidates):
        raise ValueError("RERANK_SCORE_COUNT_MISMATCH")
    scored = tuple(
        RankedCandidate(
            citation=candidate.citation,
            dense_score=candidate.dense_score,
            rerank_score=score,
        )
        for candidate, score in zip(candidates, scores, strict=True)
    )
    return tuple(
        sorted(
            scored,
            key=lambda candidate: (
                -(candidate.rerank_score or 0.0),
                -candidate.dense_score,
                candidate.citation.chunk_id,
            ),
        )[:limit]
    )
