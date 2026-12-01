"""Deterministic first-pass Claim-Evidence verification.

This module deliberately has no model dependency. Its contract is the stable
boundary for later BGE/reranker/Qwen implementations.
"""

import json
import re
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.kb.builder import derive_chunks, sha256_file
from src.kb.contracts import KBChunk, KBSource

ClaimKind = Literal["efficacy", "absolute", "time", "medical", "endorsement"]
ClaimStatus = Literal["supported", "contradicted", "not_found"]


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    claim_id: str = Field(pattern=r"^claim_[0-9]{3}$")
    text: str = Field(min_length=1)
    kind: ClaimKind
    char_start: int = Field(ge=0)
    char_end: int = Field(gt=0)
    context_text: str = Field(min_length=1)
    context_start: int = Field(ge=0)
    context_end: int = Field(gt=0)
    keywords: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def keyword_is_inside_context(self) -> Self:
        if not (
            self.context_start <= self.char_start < self.char_end <= self.context_end
        ):
            raise ValueError("CLAIM_SPAN_OUTSIDE_CONTEXT")
        relative_start = self.char_start - self.context_start
        relative_end = self.char_end - self.context_start
        if self.context_text[relative_start:relative_end] != self.text:
            raise ValueError("CLAIM_TEXT_CONTEXT_MISMATCH")
        return self


class ClaimCitation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    document_id: str
    chunk_id: str
    text: str
    source_url: str
    source_sha256: str
    char_start: int = Field(ge=0)
    char_end: int = Field(gt=0)


class ClaimResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    claim: Claim
    status: ClaimStatus
    citations: tuple[ClaimCitation, ...] = ()
    reason: str = Field(min_length=1)


_RULES: tuple[tuple[ClaimKind, tuple[str, ...]], ...] = (
    ("absolute", ("全部", "零毛孔", "永久", "100%", "彻底")),
    ("time", ("天见效", "天消失", "天", "立刻", "马上", "一夜")),
    ("medical", ("治疗", "药效", "治愈", "抗炎", "消炎")),
    ("endorsement", ("专家推荐", "医生推荐", "权威认证", "官方认证")),
    ("efficacy", ("美白", "祛斑", "抗皱", "淡纹", "保湿", "修护", "紧致")),
)

_CLAUSE_SEPARATORS = "，。；！？!?\n"


def _claim_context(text: str, start: int, end: int) -> tuple[str, int, int]:
    left = max(text.rfind(separator, 0, start) for separator in _CLAUSE_SEPARATORS)
    right_candidates = [
        position
        for separator in _CLAUSE_SEPARATORS
        if (position := text.find(separator, end)) >= 0
    ]
    right = min(right_candidates, default=len(text))
    raw_context = text[left + 1 : right]
    leading = len(raw_context) - len(raw_context.lstrip())
    context = raw_context.strip()
    context_start = left + 1 + leading
    return context, context_start, context_start + len(context)


def extract_claims(text: str) -> tuple[Claim, ...]:
    """Extract rule hits while retaining original text spans."""
    claims: list[Claim] = []
    seen: set[tuple[int, str]] = set()
    for kind, keywords in _RULES:
        for keyword in keywords:
            for match in re.finditer(re.escape(keyword), text, flags=re.IGNORECASE):
                key = (match.start(), keyword)
                if key in seen:
                    continue
                seen.add(key)
                context, context_start, context_end = _claim_context(
                    text, match.start(), match.end()
                )
                claims.append(
                    Claim(
                        claim_id=f"claim_{len(claims) + 1:03d}",
                        text=match.group(0),
                        kind=kind,
                        char_start=match.start(),
                        char_end=match.end(),
                        context_text=context,
                        context_start=context_start,
                        context_end=context_end,
                        keywords=(keyword,),
                    )
                )
    return tuple(sorted(claims, key=lambda item: item.char_start))


class OfflineClaimVerifier:
    """Keyword retrieval over the frozen JSONL KB with auditable citations."""

    def __init__(self, kb_root: Path):
        self.kb_root = kb_root
        self.chunks = tuple(
            KBChunk.model_validate(json.loads(line))
            for line in (kb_root / "chunks.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        )
        source_list = [
            KBSource.model_validate(json.loads(line))
            for line in (kb_root / "source_catalog.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        if len({source.document_id for source in source_list}) != len(source_list):
            raise ValueError("DUPLICATE_SOURCE_ID")
        self.sources = {source.document_id: source for source in source_list}
        for source in self.sources.values():
            if sha256_file(kb_root / source.local_path) != source.source_sha256:
                raise ValueError(f"SOURCE_HASH_MISMATCH: {source.document_id}")
        source_texts = {
            source.document_id: (kb_root / source.local_path).read_text(
                encoding="utf-8"
            )
            for source in self.sources.values()
        }
        chunk_ids: set[str] = set()
        for chunk in self.chunks:
            if chunk.document_id not in self.sources:
                raise ValueError(f"UNKNOWN_DOCUMENT: {chunk.document_id}")
            if chunk.source_sha256 != self.sources[chunk.document_id].source_sha256:
                raise ValueError(f"CHUNK_SOURCE_HASH_MISMATCH: {chunk.chunk_id}")
            if chunk.chunk_id in chunk_ids:
                raise ValueError(f"DUPLICATE_CHUNK_ID: {chunk.chunk_id}")
            chunk_ids.add(chunk.chunk_id)
            source_text = source_texts[chunk.document_id]
            if chunk.char_end > len(source_text):
                raise ValueError(f"CHUNK_SPAN_OUT_OF_RANGE: {chunk.chunk_id}")
            if source_text[chunk.char_start : chunk.char_end] != chunk.text:
                raise ValueError(f"CHUNK_TEXT_MISMATCH: {chunk.chunk_id}")
        expected_chunks = tuple(
            chunk
            for source in sorted(
                self.sources.values(), key=lambda item: item.document_id
            )
            for chunk in derive_chunks(source, source_texts[source.document_id])
        )
        if self.chunks != expected_chunks:
            raise ValueError("CHUNK_INDEX_MISMATCH")

    def verify(self, claim: Claim, limit: int = 3) -> ClaimResult:
        candidates = [
            chunk
            for chunk in self.chunks
            if any(
                keyword.casefold() in chunk.text.casefold()
                for keyword in claim.keywords
            )
        ]
        candidates.sort(key=lambda chunk: (chunk.document_id, chunk.chunk_id))
        citations = tuple(
            ClaimCitation(
                document_id=chunk.document_id,
                chunk_id=chunk.chunk_id,
                text=chunk.text,
                source_url=self.sources[chunk.document_id].source_url,
                source_sha256=chunk.source_sha256,
                char_start=chunk.char_start,
                char_end=chunk.char_end,
            )
            for chunk in candidates[:limit]
        )
        if not citations:
            return ClaimResult(
                claim=claim,
                status="not_found",
                reason="当前离线知识库未找到足够依据；not_found 不等于宣称为假。",
            )
        return ClaimResult(
            claim=claim,
            status="supported",
            citations=citations,
            reason="规则召回命中候选来源；最终语义判断需由后续复核器确认。",
        )
