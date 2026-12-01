"""Formal claim-verification Evidence adapter for the model RAG pipeline."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Protocol

from src.claims.model_pipeline import ModelClaimResult
from src.claims.rag import Claim, extract_claims
from src.schemas.case import Case
from src.schemas.evidence import Evidence
from src.schemas.references import validate_evidence_context

from .base import (
    AdapterError,
    AdapterRunContext,
    sha256_bytes,
    validate_evidence_artifacts,
    write_artifact_set,
)


class ClaimVerificationPipeline(Protocol):
    """Minimum pipeline boundary needed by the Evidence adapter."""

    def verify(self, claims: tuple[Claim, ...]) -> tuple[ModelClaimResult, ...]: ...


def _json_bytes(payload: object) -> bytes:
    try:
        return (
            json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            + "\n"
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise AdapterError(
            "ARTIFACT_WRITE_FAILED", "could not encode claim RAG artifact"
        ) from exc


class ClaimRagAdapter:
    """Convert aggregate per-claim model results into one auditable Evidence."""

    def __init__(
        self,
        pipeline: ClaimVerificationPipeline,
        *,
        model_revision: str,
    ) -> None:
        self._pipeline = pipeline
        self._model_revision = model_revision

    def analyze(self, case: Case, run_context: AdapterRunContext) -> list[Evidence]:
        if run_context.run.case_id != case.case_id:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED", "Run does not belong to the supplied Case"
            )
        text = case.post.content
        claims = extract_claims(text)
        results = self._verify(claims)
        statuses = [result.status for result in results]
        relation_status = self._relation_status(statuses)
        contradicted_count = statuses.count("contradicted")
        supported_count = statuses.count("supported")
        not_found_count = statuses.count("not_found")
        finding = (
            f"识别 {len(claims)} 条可核验宣称：支持 {supported_count} 条、"
            f"反驳 {contradicted_count} 条、证据不足 {not_found_count} 条。"
            if claims
            else "帖子正文未识别到当前规则覆盖的可核验功效宣称。"
        )
        fallback_count = sum(result.fallback_used for result in results)
        input_sha256 = sha256_bytes(text.encode("utf-8"))
        raw_payload = _json_bytes(
            {
                "schema_version": "1.0",
                "case_id": case.case_id,
                "run_id": run_context.run.run_id,
                "input_sha256": input_sha256,
                "model_revision": self._model_revision,
                "results": [json.loads(result.model_dump_json()) for result in results],
            }
        )
        summary_payload = _json_bytes(
            {
                "schema_version": "1.0",
                "claim_count": len(claims),
                "supported_count": supported_count,
                "contradicted_count": contradicted_count,
                "not_found_count": not_found_count,
                "fallback_count": fallback_count,
                "relation_status": relation_status,
                "risk_score": 0.0,
                "risk_semantics": "uncalibrated_no_probability_claim",
            }
        )
        artifact_directory = run_context.artifact_directory(case.case_id)
        raw_relative = artifact_directory / "claim_rag_raw.json"
        summary_relative = artifact_directory / "claim_rag_summary.json"
        payloads = {
            "claim_rag_raw.json": raw_payload,
            "claim_rag_summary.json": summary_payload,
        }
        hashes = {name: sha256_bytes(payload) for name, payload in payloads.items()}
        limitations = [
            "宣称提取基于有限规则，未命中不等于不存在风险宣称。",
            "检索与复核结论只覆盖冻结知识库内容，不能替代临床或监管认定。",
            "模型输出及聚合比例均未校准为真假概率。",
        ]
        if fallback_count:
            limitations.append("部分或全部宣称使用安全降级，不能形成支持或反驳结论。")
        evidence = Evidence.model_validate(
            {
                "schema_version": "1.1",
                "evidence_id": run_context.evidence_id,
                "case_id": case.case_id,
                "run_id": run_context.run.run_id,
                "dimension": "claim_verification",
                "finding": finding,
                "producer": {
                    "method": "bge_m3_reranker_qwen_claim_rag_v1",
                    "model_name": "BGE-M3 + bge-reranker-v2-m3 + Qwen3.5-4B",
                    "model_revision": self._model_revision,
                    "role": "claim_evidence_reviewer",
                    "preprocess_version": "claim_rules_v1_kb_chunks_v1",
                },
                "score": {
                    "raw_score": (contradicted_count / len(claims) if claims else 0.0),
                    "calibrated_score": None,
                    "risk_score": 0.0,
                    "evidence_strength": (
                        "medium"
                        if relation_status in {"supports", "contradicts"}
                        else "low"
                    ),
                    "input_quality": "acceptable",
                    "threshold_version": "claim_rag_aggregate_v1_uncalibrated",
                },
                "provenance": {
                    "input_sha256": input_sha256,
                    "artifacts": [
                        {
                            "artifact_id": "art_claim_rag_raw",
                            "kind": "raw_output",
                            "path": raw_relative.as_posix(),
                            "sha256": hashes["claim_rag_raw.json"],
                            "media_type": "application/json",
                        },
                        {
                            "artifact_id": "art_claim_rag_summary",
                            "kind": "visualization",
                            "path": summary_relative.as_posix(),
                            "sha256": hashes["claim_rag_summary.json"],
                            "media_type": "application/json",
                        },
                    ],
                    "source_refs": [
                        {
                            "target_type": "text",
                            "target_id": "post.content",
                            "sha256": input_sha256,
                        }
                    ],
                },
                "localization": {
                    "target_type": "text",
                    "target_id": "post.content",
                    "coordinate_space": None,
                    "mask_artifact_id": None,
                    "text_span": {"start": 0, "end": len(text)},
                    "comment_ids": [],
                    "transform_chain": [],
                },
                "relation": {
                    "status": relation_status,
                    "claim_ids": [claim.claim_id for claim in claims],
                },
                "limitations": limitations,
                "created_at": run_context.created_at,
            }
        )
        validate_evidence_context(case, run_context.run, [evidence])
        write_artifact_set(
            output_root=run_context.resolved_output_root,
            directory=artifact_directory,
            payloads=payloads,
            overwrite=run_context.allow_artifact_overwrite,
            post_publish_validate=lambda: validate_evidence_artifacts(
                evidence, run_context.resolved_output_root
            ),
        )
        return [evidence]

    def _verify(self, claims: tuple[Claim, ...]) -> tuple[ModelClaimResult, ...]:
        if not claims:
            return ()
        try:
            results = self._pipeline.verify(claims)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            raise AdapterError("CLAIM_RAG_RUN_FAILED", str(exc)) from exc
        if len(results) != len(claims) or tuple(
            result.claim.claim_id for result in results
        ) != tuple(claim.claim_id for claim in claims):
            raise AdapterError(
                "CLAIM_RAG_OUTPUT_INVALID", "pipeline result set does not match claims"
            )
        return results

    @staticmethod
    def _relation_status(statuses: Sequence[str]) -> str:
        if "contradicted" in statuses:
            return "contradicts"
        if statuses and set(statuses) == {"supported"}:
            return "supports"
        return "insufficient"
