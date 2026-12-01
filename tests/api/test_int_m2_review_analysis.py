import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from services.api.fixture_analysis import build_fixture_analysis
from services.api.real_analysis import (
    RealAnalysisError,
    RealAnalysisRunner,
    _ModuleResult,
)
from src.schemas import Case, Evidence


def _evidence_for_dimension(
    source: Evidence,
    evidence_id: str,
    dimension: str,
    risk_score: float,
    *,
    relation_status: str | None = None,
    method: str | None = None,
    input_quality: str | None = None,
) -> Evidence:
    payload = source.model_dump(mode="json")
    payload["evidence_id"] = evidence_id
    payload["dimension"] = dimension
    payload["score"]["risk_score"] = risk_score
    payload["score"]["raw_score"] = risk_score
    payload["producer"]["role"] = f"{dimension}_test"
    if method is not None:
        payload["producer"]["method"] = method
    elif dimension == "image_forensics":
        payload["producer"]["method"] = "mediapipe_alignment_v1"
    payload["finding"] = f"{dimension} finding"
    if relation_status is not None:
        payload["relation"]["status"] = relation_status
    if input_quality is not None:
        payload["score"]["input_quality"] = input_quality
    return Evidence.model_validate(payload)


def test_int_m2_report_and_run_include_review_evidence(valid_case: Case) -> None:
    now = datetime.fromisoformat("2026-09-10T18:00:00+08:00")
    _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    source = base_evidence[0]
    ocr = _evidence_for_dimension(source, "EV_OCR_INT_M2", "content_parsing", 0.1)
    face = _evidence_for_dimension(source, "EV_FACE_INT_M2", "image_forensics", 0.3)
    review = _evidence_for_dimension(
        source,
        "EV_REVIEW_INT_M2",
        "review_forensics",
        0.6,
        relation_status="supports",
    )
    results = tuple(
        _ModuleResult(
            evidence=evidence,
            started_at=now,
            finished_at=now + timedelta(milliseconds=index + 1),
            duration_ms=index + 1,
        )
        for index, evidence in enumerate((ocr, face, review))
    )
    active = RealAnalysisRunner._build_active_run(valid_case.case_id, "run_int_m2", now)
    run = RealAnalysisRunner._build_completed_run(
        active,
        report_id="report_int_m2",
        finished_at=results[-1].finished_at,
        duration_ms=3,
        ocr=results[0],
        face=results[1],
        review=results[2],
        timeout_ms=180_000,
    )
    report = RealAnalysisRunner._build_report(
        valid_case,
        run,
        report_id="report_int_m2",
        evidence_list=(ocr, face, review),
        duration_ms=3,
    )

    assert [module.module_name for module in run.modules] == [
        "ppocr_v6",
        "mediapipe_face",
        "review_forensics",
    ]
    review_dimension = next(
        item for item in report.dimensions if item.dimension.value == "review_forensics"
    )
    assert review_dimension.status.value == "completed"
    assert review_dimension.evidence_ids == (review.evidence_id,)
    assert report.overall.risk_score == 0.6
    assert report.overall.fusion_version == "int_m2_quality_gated_rules_v2"
    assert set(report.supporting_evidence_ids) == {
        ocr.evidence_id,
        face.evidence_id,
        review.evidence_id,
    }


def test_claim_rag_completes_claim_dimension_and_routes_conflict(
    valid_case: Case,
) -> None:
    now = datetime.fromisoformat("2026-09-11T22:00:00+08:00")
    _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    source = base_evidence[0]
    ocr = _evidence_for_dimension(source, "EV_OCR_RAG", "content_parsing", 0.1)
    face = _evidence_for_dimension(
        source,
        "EV_FACE_RAG",
        "image_forensics",
        0.2,
        method="mediapipe_alignment_v1",
    )
    rag = _evidence_for_dimension(
        source,
        "EV_RAG_INT_M2",
        "claim_verification",
        0.0,
        relation_status="contradicts",
        method="bge_m3_reranker_qwen_claim_rag_v1",
    )
    results = tuple(
        _ModuleResult(evidence=item, started_at=now, finished_at=now, duration_ms=0)
        for item in (ocr, face, rag)
    )
    active = RealAnalysisRunner._build_active_run(valid_case.case_id, "run_rag", now)
    run = RealAnalysisRunner._build_completed_run(
        active,
        report_id="report_rag",
        finished_at=now,
        duration_ms=0,
        ocr=results[0],
        face=results[1],
        rag=results[2],
        timeout_ms=180_000,
    )
    report = RealAnalysisRunner._build_report(
        valid_case,
        run,
        report_id="report_rag",
        evidence_list=(ocr, face, rag),
        duration_ms=0,
    )

    assert [module.module_name for module in run.modules] == [
        "ppocr_v6",
        "mediapipe_face",
        "claim_verification_rag",
    ]
    dimension = next(
        item
        for item in report.dimensions
        if item.dimension.value == "claim_verification"
    )
    assert dimension.status.value == "completed"
    assert dimension.evidence_ids == (rag.evidence_id,)
    assert "宣称来源证据" not in report.missing_information
    assert rag.evidence_id in report.conflicting_evidence_ids
    assert rag.evidence_id not in report.supporting_evidence_ids
    assert report.overall.risk_score == face.score.risk_score


def test_int_m2_report_marks_missing_comments_without_review_evidence(
    valid_case: Case,
) -> None:
    now = datetime.fromisoformat("2026-09-10T18:00:00+08:00")
    base_run, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    source = base_evidence[0]
    ocr = _evidence_for_dimension(source, "EV_OCR_NO_REVIEW", "content_parsing", 0.1)
    face = _evidence_for_dimension(source, "EV_FACE_NO_REVIEW", "image_forensics", 0.2)
    run = base_run.model_copy(update={"run_id": "run_no_review"})

    report = RealAnalysisRunner._build_report(
        valid_case,
        run,
        report_id="report_no_review",
        evidence_list=(ocr, face),
        duration_ms=1,
    )

    review_dimension = next(
        item for item in report.dimensions if item.dimension.value == "review_forensics"
    )
    assert review_dimension.status.value == "unavailable"
    assert review_dimension.evidence_ids == ()
    assert "评论输入" in report.missing_information


def test_uncalibrated_review_score_without_localized_support_does_not_raise_overall(
    valid_case: Case,
) -> None:
    now = datetime.fromisoformat("2026-09-10T18:00:00+08:00")
    base_run, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    source = base_evidence[0]
    ocr = _evidence_for_dimension(source, "EV_OCR_SAFE", "content_parsing", 0.1)
    face = _evidence_for_dimension(source, "EV_FACE_SAFE", "image_forensics", 0.2)
    review = _evidence_for_dimension(
        source,
        "EV_REVIEW_UNCALIBRATED",
        "review_forensics",
        0.9,
        relation_status="insufficient",
    )

    report = RealAnalysisRunner._build_report(
        valid_case,
        base_run,
        report_id="report_uncalibrated_review",
        evidence_list=(ocr, face, review),
        duration_ms=1,
    )

    assert report.overall.risk_score == face.score.risk_score


def test_aigc_modules_share_image_dimension_without_overwriting_face(
    valid_case: Case,
) -> None:
    now = datetime.fromisoformat("2026-09-10T18:00:00+08:00")
    _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    source = base_evidence[0]
    ocr = _evidence_for_dimension(source, "EV_OCR_AIGC", "content_parsing", 0.1)
    face = _evidence_for_dimension(source, "EV_FACE_AIGC", "image_forensics", 0.2)
    co_spy = _evidence_for_dimension(
        source,
        "EV_COSPY_AIGC",
        "image_forensics",
        0.8,
        relation_status="supports",
        method="co_spy_progan_fusion_v1",
    )
    aide = _evidence_for_dimension(
        source,
        "EV_AIDE_AIGC",
        "image_forensics",
        0.9,
        relation_status="insufficient",
        method="aide_progan_classifier_v1",
    )
    results = tuple(
        _ModuleResult(
            evidence=evidence,
            started_at=now,
            finished_at=now + timedelta(milliseconds=index + 1),
            duration_ms=index + 1,
        )
        for index, evidence in enumerate((ocr, face, co_spy, aide))
    )
    active = RealAnalysisRunner._build_active_run(valid_case.case_id, "run_aigc", now)
    run = RealAnalysisRunner._build_completed_run(
        active,
        report_id="report_aigc",
        finished_at=results[-1].finished_at,
        duration_ms=4,
        ocr=results[0],
        face=results[1],
        co_spy=results[2],
        aide=results[3],
        timeout_ms=180_000,
    )
    report = RealAnalysisRunner._build_report(
        valid_case,
        run,
        report_id="report_aigc",
        evidence_list=(ocr, face, co_spy, aide),
        duration_ms=4,
    )

    assert [module.module_name for module in run.modules] == [
        "ppocr_v6",
        "mediapipe_face",
        "co_spy",
        "aide",
    ]
    image_dimension = next(
        item for item in report.dimensions if item.dimension.value == "image_forensics"
    )
    assert image_dimension.evidence_ids == (
        face.evidence_id,
        co_spy.evidence_id,
        aide.evidence_id,
    )
    assert image_dimension.risk_score == 0.9
    assert report.overall.risk_score == 0.8


def test_degraded_aigc_score_is_auditable_but_does_not_raise_overall(
    valid_case: Case,
) -> None:
    now = datetime.fromisoformat("2026-09-11T23:00:00+08:00")
    base_run, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    source = base_evidence[0]
    ocr = _evidence_for_dimension(
        source,
        "EV_OCR_DEGRADED_AIGC",
        "content_parsing",
        0.1,
    )
    face = _evidence_for_dimension(
        source,
        "EV_FACE_DEGRADED_AIGC",
        "image_forensics",
        0.2,
    )
    co_spy = _evidence_for_dimension(
        source,
        "EV_COSPY_DEGRADED_AIGC",
        "image_forensics",
        0.95,
        relation_status="supports",
        method="co_spy_progan_fusion_v1",
        input_quality="degraded",
    )

    report = RealAnalysisRunner._build_report(
        valid_case,
        base_run,
        report_id="report_degraded_aigc",
        evidence_list=(ocr, face, co_spy),
        duration_ms=1,
    )

    image_dimension = next(
        item for item in report.dimensions if item.dimension.value == "image_forensics"
    )
    assert image_dimension.risk_score == 0.95
    assert report.overall.risk_score == face.score.risk_score
    assert report.overall.input_quality.value == "degraded"
    assert "原始或无损图片" in report.missing_information
    assert any("原始或无损图片" in item for item in report.recommendations)
    assert any("不进入总体风险聚合" in item for item in report.limitations)


@pytest.mark.parametrize("attempts", [0, 1, 2, -1, True, "2", None])
def test_xmodal_review_status_is_read_from_hash_closed_raw_artifact(
    valid_case: Case,
    tmp_path: Path,
    attempts,
) -> None:
    now = datetime.fromisoformat("2026-09-11T23:30:00+08:00")
    _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    payload = {
        "schema_version": "1.0",
        "review": {
            "fallback_used": True,
            "failure_code": "QWEN_OUTPUT_NOT_JSON",
            "attempts": attempts,
        },
    }
    raw_bytes = (json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    relative = Path("case") / "evidence" / "cross_modal_raw.json"
    destination = tmp_path / relative
    destination.parent.mkdir(parents=True)
    destination.write_bytes(raw_bytes)
    evidence_payload = base_evidence[0].model_dump(mode="json")
    evidence_payload["evidence_id"] = "EV_XMODAL_FALLBACK"
    evidence_payload["dimension"] = "cross_modal"
    evidence_payload["producer"]["method"] = "siglip2_qwen_cross_modal_v1"
    evidence_payload["provenance"]["artifacts"] = [
        {
            "artifact_id": "art_cross_modal_raw",
            "kind": "raw_output",
            "path": relative.as_posix(),
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "media_type": "application/json",
        }
    ]
    evidence = Evidence.model_validate(evidence_payload)

    if type(attempts) is int and attempts >= 0:
        assert RealAnalysisRunner._xmodal_review_status(evidence, tmp_path) == (
            True,
            max(attempts - 1, 0),
        )
        destination.write_bytes(raw_bytes + b" ")
        with pytest.raises(RealAnalysisError, match="DATA_INTEGRITY"):
            RealAnalysisRunner._xmodal_review_status(evidence, tmp_path)
    else:
        with pytest.raises(RealAnalysisError, match="XMODAL_RUNNER_FAILED"):
            RealAnalysisRunner._xmodal_review_status(evidence, tmp_path)


def test_completed_module_reports_fallback_completed(valid_case: Case) -> None:
    now = datetime.fromisoformat("2026-09-11T23:30:00+08:00")
    _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    result = _ModuleResult(
        evidence=base_evidence[0],
        started_at=now,
        finished_at=now,
        duration_ms=0,
        fallback_used=True,
    )

    module = RealAnalysisRunner._completed_module("cross_modal", result, 300_000)

    assert module["status"] == "fallback_completed"
    assert module["fallback_used"] is True


def test_rag_fallback_status_is_read_from_hash_closed_summary(
    valid_case: Case,
    tmp_path: Path,
) -> None:
    now = datetime.fromisoformat("2026-09-11T23:40:00+08:00")
    _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    raw_bytes = b'{"fallback_count":2,"schema_version":"1.0"}\n'
    relative = Path("case") / "evidence" / "claim_rag_summary.json"
    destination = tmp_path / relative
    destination.parent.mkdir(parents=True)
    destination.write_bytes(raw_bytes)
    evidence_payload = base_evidence[0].model_dump(mode="json")
    evidence_payload["evidence_id"] = "EV_RAG_FALLBACK"
    evidence_payload["dimension"] = "claim_verification"
    evidence_payload["producer"]["method"] = "bge_m3_reranker_qwen_claim_rag_v1"
    evidence_payload["provenance"]["artifacts"] = [
        {
            "artifact_id": "art_claim_rag_summary",
            "kind": "visualization",
            "path": relative.as_posix(),
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "media_type": "application/json",
        }
    ]
    evidence = Evidence.model_validate(evidence_payload)

    assert RealAnalysisRunner._rag_fallback_used(evidence, tmp_path) is True


def test_iml_vit_adds_localization_evidence_to_image_dimension(
    valid_case: Case,
) -> None:
    now = datetime.fromisoformat("2026-09-11T22:10:00+08:00")
    _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    source = base_evidence[0]
    ocr = _evidence_for_dimension(source, "EV_OCR_IML", "content_parsing", 0.1)
    face = _evidence_for_dimension(
        source,
        "EV_FACE_IML",
        "image_forensics",
        0.2,
        method="mediapipe_alignment_v1",
    )
    iml = _evidence_for_dimension(
        source,
        "EV_IML_INT_M2",
        "image_forensics",
        0.35,
        relation_status="supports",
        method="iml_vit_localization_v1",
    )
    results = tuple(
        _ModuleResult(evidence=item, started_at=now, finished_at=now, duration_ms=0)
        for item in (ocr, face, iml)
    )
    active = RealAnalysisRunner._build_active_run(valid_case.case_id, "run_iml", now)
    run = RealAnalysisRunner._build_completed_run(
        active,
        report_id="report_iml",
        finished_at=now,
        duration_ms=0,
        ocr=results[0],
        face=results[1],
        iml_vit=results[2],
        timeout_ms=180_000,
    )
    report = RealAnalysisRunner._build_report(
        valid_case,
        run,
        report_id="report_iml",
        evidence_list=(ocr, face, iml),
        duration_ms=0,
    )

    assert [module.module_name for module in run.modules] == [
        "ppocr_v6",
        "mediapipe_face",
        "iml_vit",
    ]
    image_dimension = next(
        item for item in report.dimensions if item.dimension.value == "image_forensics"
    )
    assert image_dimension.evidence_ids == (face.evidence_id, iml.evidence_id)
    assert image_dimension.risk_score == iml.score.risk_score
    assert report.overall.risk_score == iml.score.risk_score


def test_cross_modal_evidence_is_a_completed_same_run_dimension(
    valid_case: Case,
) -> None:
    now = datetime.fromisoformat("2026-09-11T20:00:00+08:00")
    _, base_evidence, _ = build_fixture_analysis(valid_case, now=now)
    source = base_evidence[0]
    ocr = _evidence_for_dimension(source, "EV_OCR_XMODAL", "content_parsing", 0.1)
    face = _evidence_for_dimension(
        source,
        "EV_FACE_XMODAL",
        "image_forensics",
        0.2,
        method="mediapipe_alignment_v1",
    )
    cross_modal = _evidence_for_dimension(
        source,
        "EV_XMODAL_INT_M2",
        "cross_modal",
        0.0,
        relation_status="contradicts",
        method="siglip2_qwen_cross_modal_v1",
    )
    results = tuple(
        _ModuleResult(
            evidence=evidence,
            started_at=now,
            finished_at=now + timedelta(milliseconds=index + 1),
            duration_ms=index + 1,
        )
        for index, evidence in enumerate((ocr, face, cross_modal))
    )
    active = RealAnalysisRunner._build_active_run(valid_case.case_id, "run_xmodal", now)
    run = RealAnalysisRunner._build_completed_run(
        active,
        report_id="report_xmodal",
        finished_at=results[-1].finished_at,
        duration_ms=3,
        ocr=results[0],
        face=results[1],
        xmodal=results[2],
        timeout_ms=180_000,
    )
    report = RealAnalysisRunner._build_report(
        valid_case,
        run,
        report_id="report_xmodal",
        evidence_list=(ocr, face, cross_modal),
        duration_ms=3,
    )

    assert [module.module_name for module in run.modules] == [
        "ppocr_v6",
        "mediapipe_face",
        "cross_modal",
    ]
    dimension = next(
        item for item in report.dimensions if item.dimension.value == "cross_modal"
    )
    assert dimension.status.value == "completed"
    assert dimension.evidence_ids == (cross_modal.evidence_id,)
    assert dimension.summary == cross_modal.finding
    assert "可判定的语义一致性模型结果" not in report.missing_information
    assert report.conflicting_evidence_ids == (cross_modal.evidence_id,)
    assert cross_modal.evidence_id not in report.supporting_evidence_ids
    assert report.overall.risk_score == face.score.risk_score
