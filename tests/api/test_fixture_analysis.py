from __future__ import annotations

from datetime import datetime, timezone

import pytest

from services.api.fixture_analysis import build_fixture_analysis
from src.schemas import (
    Case,
    validate_evidence_context,
    validate_report_references,
    validate_run_evidence_references,
)

FIXED_TIME = datetime(2026, 8, 6, 12, 0, tzinfo=timezone.utc)


def test_fixture_analysis_builds_contract_valid_linked_snapshots(
    valid_case: Case,
) -> None:
    run, evidence_list, report = build_fixture_analysis(valid_case, now=FIXED_TIME)

    assert run.status == "completed"
    assert run.runtime_profile == "local_fixture"
    assert run.report_id == report.report_id
    assert len(evidence_list) == 1
    evidence = evidence_list[0]
    target = valid_case.post.images[-1]
    assert evidence.schema_version == "1.1"
    assert evidence.case_id == valid_case.case_id
    assert evidence.run_id == run.run_id
    assert evidence.localization.target_id == target.image_id
    assert evidence.provenance.input_sha256 == target.sha256
    assert evidence.provenance.artifacts == ()
    assert evidence.producer.role == "demo_fixture"
    assert {dimension.dimension for dimension in report.dimensions} == {
        "claim_verification",
        "image_forensics",
        "review_forensics",
        "cross_modal",
    }
    assert report.overall.fusion_version == "demo_fixture_v1"
    assert any("固定演示结果" in item for item in report.limitations)

    validate_evidence_context(valid_case, run, evidence_list)
    validate_run_evidence_references(run, evidence_list)
    validate_report_references(report, evidence_list)


def test_fixture_analysis_uses_real_image_for_single_image_case(
    valid_case: Case,
) -> None:
    payload = valid_case.model_dump(mode="json")
    payload["post"]["images"] = payload["post"]["images"][:1]
    single_image_case = Case.model_validate(payload)

    run, evidence_list, report = build_fixture_analysis(
        single_image_case,
        now=FIXED_TIME,
    )

    evidence = evidence_list[0]
    only_image = single_image_case.post.images[0]
    assert evidence.localization.target_id == only_image.image_id
    assert evidence.provenance.input_sha256 == only_image.sha256
    validate_evidence_context(single_image_case, run, evidence_list)
    validate_run_evidence_references(run, evidence_list)
    validate_report_references(report, evidence_list)


@pytest.mark.parametrize("marker", ["demo_fixture", "固定演示结果"])
def test_fixture_analysis_never_presents_itself_as_real_detection(
    valid_case: Case,
    marker: str,
) -> None:
    _run, evidence_list, report = build_fixture_analysis(valid_case, now=FIXED_TIME)
    serialized = " ".join(
        [
            evidence_list[0].model_dump_json(),
            report.model_dump_json(),
        ]
    )

    assert marker in serialized
