"""Orchestrate BGE retrieval, reranking and constrained Qwen review."""

from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .model_rag import (
    DenseClaimRetriever,
    EmbeddingBackend,
    RankedCandidate,
    RerankerBackend,
    rerank_candidates,
)
from .qwen_review import EvidenceReviewer
from .rag import Claim, ClaimCitation, ClaimStatus, OfflineClaimVerifier


class ModelClaimResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    claim: Claim
    status: ClaimStatus
    evidence_scope: Literal["product_specific", "regulatory_context", "none"]
    citations: tuple[ClaimCitation, ...] = ()
    reason: str = Field(min_length=1)
    candidates: tuple[RankedCandidate, ...] = ()
    retrieval_revision: str | None = None
    reranker_revision: str | None = None
    reviewer_revision: str | None = None
    fallback_used: bool = False
    failure_code: str | None = None

    @model_validator(mode="after")
    def result_semantics_are_safe(self) -> Self:
        if self.status == "not_found" and self.citations:
            raise ValueError("NOT_FOUND_MUST_HAVE_ZERO_CITATIONS")
        if self.status != "not_found" and self.evidence_scope != "product_specific":
            raise ValueError("VERDICT_REQUIRES_PRODUCT_SPECIFIC_EVIDENCE")
        return self


def _close(backend: object) -> None:
    close = getattr(backend, "close", None)
    if callable(close):
        try:
            close()
        except (ImportError, OSError, RuntimeError, ValueError):
            pass


def _failure_code(error: Exception) -> str:
    if isinstance(error, ModuleNotFoundError):
        module = (error.name or str(error)).split(".", maxsplit=1)[0]
        return {
            "torch": "TORCH_DEPENDENCY_MISSING",
            "sentence_transformers": "SENTENCE_TRANSFORMERS_DEPENDENCY_MISSING",
            "transformers": "TRANSFORMERS_DEPENDENCY_MISSING",
            "bitsandbytes": "BITSANDBYTES_DEPENDENCY_MISSING",
        }.get(module, "MODEL_DEPENDENCY_MISSING")
    if isinstance(error, ImportError):
        return "MODEL_DEPENDENCY_MISSING"
    value = str(error).split(":", maxsplit=1)[0].strip()
    return value if value.isupper() else "MODEL_PIPELINE_FAILED"


class ModelClaimPipeline:
    def __init__(
        self,
        kb_root: Path,
        embedding_backend: EmbeddingBackend,
        reranker_backend: RerankerBackend,
        reviewer: EvidenceReviewer,
    ):
        self.kb_root = kb_root
        self.embedding_backend = embedding_backend
        self.reranker_backend = reranker_backend
        self.reviewer = reviewer
        self.offline_verifier = OfflineClaimVerifier(kb_root)

    def verify(self, claims: tuple[Claim, ...]) -> tuple[ModelClaimResult, ...]:
        try:
            retriever = DenseClaimRetriever(self.kb_root, self.embedding_backend)
            dense_by_claim = {
                claim.claim_id: retriever.retrieve(claim, limit=20) for claim in claims
            }
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            return self.fallback_all(claims, error)
        finally:
            _close(self.embedding_backend)

        try:
            ranked_by_claim = {
                claim.claim_id: rerank_candidates(
                    claim,
                    dense_by_claim[claim.claim_id],
                    self.reranker_backend,
                    limit=5,
                )
                for claim in claims
            }
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            return self.fallback_all(claims, error)
        finally:
            _close(self.reranker_backend)

        results: list[ModelClaimResult] = []
        try:
            for claim in claims:
                candidates = ranked_by_claim[claim.claim_id]
                try:
                    decision = self.reviewer.review(claim, candidates)
                    selected = set(decision.selected_chunk_ids)
                    citations = tuple(
                        candidate.citation
                        for candidate in candidates
                        if candidate.citation.chunk_id in selected
                    )
                    if decision.status != "not_found" and not all(
                        self.offline_verifier.sources[citation.document_id].source_type
                        == "brand_first_party"
                        for citation in citations
                    ):
                        raise ValueError("QWEN_EVIDENCE_SCOPE_MISMATCH")
                    results.append(
                        ModelClaimResult(
                            claim=claim,
                            status=decision.status,
                            evidence_scope=decision.evidence_scope,
                            citations=citations,
                            reason=decision.reason,
                            candidates=candidates,
                            retrieval_revision=self.embedding_backend.revision,
                            reranker_revision=self.reranker_backend.revision,
                            reviewer_revision=self.reviewer.revision,
                        )
                    )
                except (ImportError, OSError, RuntimeError, ValueError) as error:
                    results.append(self._fallback(claim, error, candidates))
        finally:
            _close(self.reviewer)
        return tuple(results)

    def fallback_all(
        self, claims: tuple[Claim, ...], error: Exception
    ) -> tuple[ModelClaimResult, ...]:
        return tuple(self._fallback(claim, error, ()) for claim in claims)

    def _fallback(
        self,
        claim: Claim,
        error: Exception,
        candidates: tuple[RankedCandidate, ...],
    ) -> ModelClaimResult:
        offline = self.offline_verifier.verify(claim)
        offline_found_candidates = offline.status == "supported"
        return ModelClaimResult(
            claim=claim,
            status="not_found",
            evidence_scope=(
                "regulatory_context" if offline_found_candidates else "none"
            ),
            citations=(),
            reason=(
                "模型链不可用；离线规则仅保留候选，不能形成支持或反驳判定。"
                if offline_found_candidates
                else f"模型链不可用，已使用离线规则降级：{offline.reason}"
            ),
            candidates=candidates,
            retrieval_revision=getattr(self.embedding_backend, "revision", None),
            reranker_revision=getattr(self.reranker_backend, "revision", None),
            reviewer_revision=getattr(self.reviewer, "revision", None),
            fallback_used=True,
            failure_code=_failure_code(error),
        )
