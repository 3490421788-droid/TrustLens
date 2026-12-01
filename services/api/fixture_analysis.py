"""构造明确标注的本地演示分析结果。"""

from datetime import datetime
from uuid import uuid4

from src.schemas import (
    Case,
    Evidence,
    Report,
    Run,
    validate_evidence_context,
    validate_report_references,
    validate_run_evidence_references,
)


def build_fixture_analysis(
    case: Case,
    *,
    now: datetime,
) -> tuple[Run, tuple[Evidence, ...], Report]:
    target = case.post.images[-1]
    run_id = f"run_{uuid4().hex}"
    evidence_id = f"EV_FIXTURE_{uuid4().hex}"
    report_id = f"report_{uuid4().hex}"

    evidence = Evidence.model_validate(
        {
            "schema_version": "1.1",
            "evidence_id": evidence_id,
            "case_id": case.case_id,
            "run_id": run_id,
            "dimension": "image_manipulation",
            "finding": "固定演示规则已生成可追溯的图片输入记录",
            "producer": {
                "method": "demo_fixture_v1",
                "model_name": "TrustLens Fixture Adapter",
                "model_revision": "fixture-1",
                "role": "demo_fixture",
                "preprocess_version": "none",
            },
            "score": {
                "raw_score": 0.25,
                "calibrated_score": None,
                "risk_score": 0.25,
                "evidence_strength": "low",
                "input_quality": "acceptable",
                "threshold_version": "demo_fixture_v1",
            },
            "provenance": {
                "input_sha256": target.sha256,
                "artifacts": [],
                "source_refs": [],
            },
            "localization": {
                "target_type": "image",
                "target_id": target.image_id,
                "coordinate_space": "original_image_px",
                "mask_artifact_id": None,
                "text_span": None,
                "comment_ids": [],
                "transform_chain": [],
            },
            "relation": {"status": "unknown", "claim_ids": []},
            "limitations": ["demo_fixture 未读取图片内容，不能代表真实模型判断"],
            "created_at": now,
        }
    )

    report = Report.model_validate(
        {
            "schema_version": "1.0",
            "report_id": report_id,
            "case_id": case.case_id,
            "run_id": run_id,
            "overall": {
                "verdict": "insufficient",
                "risk_score": 0.25,
                "evidence_sufficiency": "low",
                "input_quality": "acceptable",
                "fusion_version": "demo_fixture_v1",
            },
            "dimensions": [
                {
                    "dimension": "claim_verification",
                    "status": "unavailable",
                    "risk_score": None,
                    "evidence_ids": [],
                    "summary": "fixture 未运行宣称核验",
                    "limitations": ["demo_fixture 不调用正式模型"],
                },
                {
                    "dimension": "image_forensics",
                    "status": "completed",
                    "risk_score": 0.25,
                    "evidence_ids": [evidence_id],
                    "summary": "仅验证图片 Evidence 合同和引用链",
                    "limitations": ["未读取图片内容，非真实鉴伪结论"],
                },
                {
                    "dimension": "review_forensics",
                    "status": "unavailable",
                    "risk_score": None,
                    "evidence_ids": [],
                    "summary": "fixture 未运行评论核验",
                    "limitations": ["demo_fixture 不调用正式模型"],
                },
                {
                    "dimension": "cross_modal",
                    "status": "unavailable",
                    "risk_score": None,
                    "evidence_ids": [],
                    "summary": "fixture 未运行跨模态核验",
                    "limitations": ["demo_fixture 不调用正式模型"],
                },
            ],
            "supporting_evidence_ids": [evidence_id],
            "conflicting_evidence_ids": [],
            "missing_information": ["正式模型输出"],
            "recommendations": ["仅用于 demo_fixture 接口联调"],
            "limitations": ["固定演示结果，不代表真实模型判断"],
            "duration_ms": 0,
        }
    )

    run = Run.model_validate(
        {
            "schema_version": "1.0",
            "run_id": run_id,
            "case_id": case.case_id,
            "status": "completed",
            "runtime_profile": "local_fixture",
            "created_at": now,
            "started_at": now,
            "finished_at": now,
            "duration_ms": 0,
            "modules": [
                {
                    "module_name": "fixture_analysis",
                    "status": "completed",
                    "started_at": now,
                    "finished_at": now,
                    "duration_ms": 0,
                    "retry_count": 0,
                    "timeout_ms": 1000,
                    "model_profile": "demo_fixture_v1",
                    "failure_code": None,
                    "fallback_used": False,
                    "is_precomputed": False,
                    "output_evidence_ids": [evidence_id],
                }
            ],
            "report_id": report_id,
            "failure_code": None,
        }
    )

    evidence_list = (evidence,)
    validate_evidence_context(case, run, evidence_list)
    validate_run_evidence_references(run, evidence_list)
    validate_report_references(report, evidence_list)
    return run, evidence_list, report
