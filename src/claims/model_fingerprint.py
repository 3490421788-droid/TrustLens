"""Canonical cross-machine fingerprint for model-backed claim results."""

import hashlib
import json
from typing import Any

from .model_pipeline import ModelClaimResult

FINGERPRINT_SCHEMA_VERSION = "rag_result_fingerprint_1.0"


def build_result_fingerprint_payload(
    input_sha256: str, results: tuple[ModelClaimResult, ...]
) -> dict[str, Any]:
    canonical_results = []
    for result in sorted(results, key=lambda item: item.claim.claim_id):
        claim = result.claim
        citations = sorted(
            result.citations,
            key=lambda item: (item.document_id, item.chunk_id),
        )
        canonical_results.append(
            {
                "claim": {
                    "claim_id": claim.claim_id,
                    "text": claim.text,
                    "kind": claim.kind,
                    "char_start": claim.char_start,
                    "char_end": claim.char_end,
                    "context_text": claim.context_text,
                    "context_start": claim.context_start,
                    "context_end": claim.context_end,
                    "keywords": list(claim.keywords),
                },
                "status": result.status,
                "evidence_scope": result.evidence_scope,
                "citations": [
                    {
                        "document_id": citation.document_id,
                        "chunk_id": citation.chunk_id,
                        "source_sha256": citation.source_sha256,
                        "char_start": citation.char_start,
                        "char_end": citation.char_end,
                    }
                    for citation in citations
                ],
                "retrieval_revision": result.retrieval_revision,
                "reranker_revision": result.reranker_revision,
                "reviewer_revision": result.reviewer_revision,
                "fallback_used": result.fallback_used,
                "failure_code": result.failure_code,
            }
        )
    return {
        "schema_version": FINGERPRINT_SCHEMA_VERSION,
        "input_sha256": input_sha256,
        "results": canonical_results,
    }


def result_fingerprint_sha256(payload: dict[str, Any]) -> str:
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
