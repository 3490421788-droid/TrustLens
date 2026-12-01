"""Review-forensics Adapter with traceable clusters and transactional artifacts."""

from __future__ import annotations

import hashlib
import json
from pathlib import PurePosixPath

from src.review_forensics import ReviewForensicsAnalyzer, render_timeline_svg
from src.review_forensics.presentation import build_review_presentation
from src.schemas.case import Case, Comment
from src.schemas.evidence import Evidence
from src.schemas.references import validate_evidence_context

from .base import (
    AdapterError,
    AdapterRunContext,
    ArtifactSetClaim,
    claim_artifact_set,
    finalize_artifact_set_claim,
    rollback_artifact_set_claim,
    sha256_bytes,
    validate_evidence_artifacts,
    write_artifact_set,
)


def _comment_payload(comment: Comment) -> bytes:
    return (
        json.dumps(
            comment.model_dump(mode="json"),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def _comment_set_sha256(comments: tuple[Comment, ...]) -> str:
    digest = hashlib.sha256()
    for comment in sorted(comments, key=lambda item: item.comment_id):
        digest.update(_comment_payload(comment))
    return digest.hexdigest()


def _raw_result_payload(result: object) -> bytes:
    try:
        if not hasattr(result, "model_dump"):
            raise TypeError("result must be a Pydantic model")
        payload = result.model_dump(mode="json")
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
            "ARTIFACT_WRITE_FAILED", "could not encode review result JSON"
        ) from exc


class ReviewForensicsAdapter:
    """Emit one Evidence 1.1 snapshot for a Case comment collection."""

    def __init__(self, analyzer: ReviewForensicsAnalyzer) -> None:
        self._analyzer = analyzer

    def analyze(self, case: Case, run_context: AdapterRunContext) -> list[Evidence]:
        if run_context.run.case_id != case.case_id:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                f"run {run_context.run.run_id} does not belong to case {case.case_id}",
            )
        if not case.comments:
            raise AdapterError(
                "INPUT_VALIDATION_FAILED",
                "review forensics requires at least one comment",
            )
        artifact_directory = run_context.artifact_directory(case.case_id)
        claim = claim_artifact_set(
            output_root=run_context.resolved_output_root,
            directory=artifact_directory,
            overwrite=run_context.allow_artifact_overwrite,
        )
        try:
            evidence = self._analyze_claimed(
                case, run_context, artifact_directory, claim
            )
        except Exception as error:
            try:
                rollback_artifact_set_claim(claim)
            except AdapterError as rollback_error:
                raise rollback_error from error
            raise
        finalize_artifact_set_claim(claim)
        return [evidence]

    def _analyze_claimed(
        self,
        case: Case,
        run_context: AdapterRunContext,
        artifact_directory: PurePosixPath,
        claim: ArtifactSetClaim,
    ) -> Evidence:
        try:
            result = self._analyzer.analyze(case.comments)
        except ModuleNotFoundError as exc:
            raise AdapterError(
                "REVIEW_DEPENDENCY_MISSING",
                f"missing review dependency: {exc.name or 'unknown'}",
            ) from exc
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            code = str(exc).split(":", maxsplit=1)[0]
            if not code.isupper():
                code = "REVIEW_ANALYSIS_FAILED"
            raise AdapterError(code, "review analysis did not complete") from exc

        presentation = build_review_presentation(case.comments, result)
        raw_json = _raw_result_payload(result)
        timeline_svg = render_timeline_svg(result)
        artifact_payloads = {
            "raw_output.json": raw_json,
            "timeline.svg": timeline_svg,
        }
        artifact_hashes = {
            name: sha256_bytes(payload) for name, payload in artifact_payloads.items()
        }
        raw_relative = artifact_directory / "raw_output.json"
        timeline_relative = artifact_directory / "timeline.svg"
        localized_ids = result.suspicious_comment_ids or tuple(
            sorted(comment.comment_id for comment in case.comments)
        )
        relation_status = (
            "supports"
            if result.suspicious_comment_ids and result.risk_score >= 0.35
            else "insufficient"
        )
        finding = (
            f"{result.comment_count} 条评论形成 {len(result.clusters)} 个模板候选簇；"
            f"最大簇占比 {result.max_cluster_ratio:.3f}，"
            f"{result.burst_window_minutes} 分钟局部集中度 "
            f"{result.burst_ratio:.3f}。"
            if result.burst_ratio is not None
            else f"{result.comment_count} 条评论形成 {len(result.clusters)} 个模板候选簇；"
            f"最大簇占比 {result.max_cluster_ratio:.3f}，时间字段不足。"
        )
        localization_scope = (
            "candidate_signals"
            if result.suspicious_comment_ids
            else "review_scope_only"
        )
        finding = finding.replace("模板候选簇", "语义主题簇")
        finding += (
            f" 定位 {len(result.suspicious_comment_ids)} 条待核查信号，其中规范化重复文字 "
            f"{len(result.duplicate_comment_ids)} 条；不代表已证实评论虚假。"
            if result.suspicious_comment_ids
            else " 未定位到待核查评论；引用列表仅表示本次审阅范围。"
        )
        evidence = Evidence.model_validate(
            {
                "schema_version": "1.1",
                "evidence_id": run_context.evidence_id,
                "case_id": case.case_id,
                "run_id": run_context.run.run_id,
                "dimension": "review_forensics",
                "finding": finding,
                "producer": {
                    "method": "bge_m3_hdbscan_review_forensics_v1",
                    "model_name": "BGE-M3 + HDBSCAN",
                    "model_revision": (
                        f"{self._analyzer.embedding_backend.revision};"
                        f"{self._analyzer.cluster_backend.revision}"
                    ),
                    "role": "review_template_and_behavior_signal",
                    "preprocess_version": "review_nfkc_whitespace_punctuation_localization_v3",
                },
                "score": {
                    "raw_score": result.raw_score,
                    "calibrated_score": None,
                    "risk_score": result.risk_score,
                    "evidence_strength": result.evidence_strength,
                    "input_quality": result.input_quality,
                    "threshold_version": "review_heuristic_uncalibrated_v1",
                },
                "provenance": {
                    "input_sha256": _comment_set_sha256(case.comments),
                    "artifacts": [
                        {
                            "artifact_id": "art_review_raw_output",
                            "kind": "raw_output",
                            "path": raw_relative.as_posix(),
                            "sha256": artifact_hashes["raw_output.json"],
                            "media_type": "application/json",
                        },
                        {
                            "artifact_id": "art_review_timeline",
                            "kind": "visualization",
                            "path": timeline_relative.as_posix(),
                            "sha256": artifact_hashes["timeline.svg"],
                            "media_type": "image/svg+xml",
                        },
                    ],
                    "source_refs": [
                        {
                            "target_type": "comment",
                            "target_id": comment.comment_id,
                            "sha256": sha256_bytes(_comment_payload(comment)),
                        }
                        for comment in sorted(
                            case.comments, key=lambda item: item.comment_id
                        )
                    ],
                },
                "localization": {
                    "target_type": "comment",
                    "target_id": localized_ids[0],
                    "coordinate_space": None,
                    "mask_artifact_id": None,
                    "text_span": None,
                    "comment_ids": list(localized_ids),
                    "transform_chain": [
                        {
                            "operation": "custom",
                            "name": "review_text_normalize",
                            "parameters": {
                                "unicode": "NFKC",
                                "collapse_whitespace": True,
                                "collapse_repeated_punctuation": True,
                                "original_text_preserved": True,
                            },
                        },
                        {
                            "operation": "custom",
                            "name": "review_embedding",
                            "parameters": {
                                "model_revision": self._analyzer.embedding_backend.revision,
                                "normalize_embeddings": True,
                            },
                        },
                        {
                            "operation": "custom",
                            "name": "review_clustering",
                            "parameters": {
                                "cluster_revision": self._analyzer.cluster_backend.revision,
                                "cluster_ids_canonicalized": True,
                            },
                        },
                        {
                            "operation": "custom",
                            "name": "review_signal_presentation",
                            "parameters": presentation,
                        },
                    ],
                },
                "relation": {
                    "status": relation_status,
                    "claim_ids": list(run_context.claim_ids),
                },
                "limitations": list(result.limitations)
                + [
                    f"localization_scope={localization_scope}；review_scope_only 时 comment_ids 不是异常高亮列表。"
                ],
                "created_at": run_context.created_at,
            }
        )
        validate_evidence_context(case, run_context.run, [evidence])
        write_artifact_set(
            output_root=run_context.resolved_output_root,
            directory=artifact_directory,
            payloads=artifact_payloads,
            overwrite=False,
            post_publish_validate=lambda: validate_evidence_artifacts(
                evidence, run_context.resolved_output_root
            ),
            claim=claim,
        )
        return evidence

    def health_check(self) -> dict[str, object]:
        return {
            "status": "configured",
            "embedding_revision": self._analyzer.embedding_backend.revision,
            "cluster_revision": self._analyzer.cluster_backend.revision,
            "profile": "local_fallback",
            "requires_inference_smoke": True,
        }

    def close(self) -> None:
        close = getattr(self._analyzer.embedding_backend, "close", None)
        if callable(close):
            close()
