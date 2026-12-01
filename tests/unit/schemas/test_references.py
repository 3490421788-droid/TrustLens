from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest

from src.schemas.case import Case
from src.schemas.evidence import Evidence
from src.schemas.references import (
    ReferenceValidationError,
    validate_evidence_context,
    validate_report_references,
    validate_run_evidence_references,
)
from src.schemas.report import Report
from src.schemas.run import Run


def build_objects(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_report_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> tuple[Case, Evidence, Report, Run]:
    return (
        Case.model_validate(valid_case_data),
        Evidence.model_validate(valid_evidence_data),
        Report.model_validate(valid_report_data),
        Run.model_validate(valid_run_data),
    )


def test_valid_references_pass(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_report_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    case, evidence, report, run = build_objects(
        valid_case_data,
        valid_evidence_data,
        valid_report_data,
        valid_run_data,
    )

    validate_evidence_context(case, run, [evidence])
    validate_report_references(report, [evidence])
    validate_run_evidence_references(run, [evidence])


@pytest.mark.parametrize("field", ["case_id", "run_id"])
def test_evidence_context_rejects_wrong_owner(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
    field: str,
) -> None:
    valid_evidence_data[field] = "other_id"
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    with pytest.raises(ReferenceValidationError, match="EV_IMG_003"):
        validate_evidence_context(case, run, [evidence])


def test_evidence_context_rejects_missing_image_target(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    valid_evidence_data["localization"]["target_id"] = "img_missing"
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    with pytest.raises(ReferenceValidationError, match="img_missing"):
        validate_evidence_context(case, run, [evidence])


def test_evidence_context_rejects_primary_image_hash_mismatch(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    valid_evidence_data["provenance"]["input_sha256"] = "a" * 64
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    with pytest.raises(
        ReferenceValidationError,
        match=r"INPUT_HASH_MISMATCH.*EV_IMG_003.*img_02",
    ):
        validate_evidence_context(case, run, [evidence])


def test_evidence_context_rejects_missing_source_image(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    valid_evidence_data["provenance"]["source_refs"] = [
        {
            "target_type": "image",
            "target_id": "img_missing",
            "sha256": "e" * 64,
        }
    ]
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    with pytest.raises(ReferenceValidationError, match=r"EV_IMG_003.*img_missing"):
        validate_evidence_context(case, run, [evidence])


def test_evidence_context_rejects_source_image_hash_mismatch(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    valid_evidence_data["provenance"]["source_refs"] = [
        {
            "target_type": "image",
            "target_id": "img_01",
            "sha256": "e" * 64,
        }
    ]
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    with pytest.raises(
        ReferenceValidationError,
        match=r"INPUT_HASH_MISMATCH.*EV_IMG_003.*img_01",
    ):
        validate_evidence_context(case, run, [evidence])


def test_generic_context_does_not_infer_mediapipe_input_count(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    valid_evidence_data["producer"]["method"] = "mediapipe_alignment_v1"
    valid_evidence_data["provenance"]["source_refs"] = [
        {
            "target_type": "image",
            "target_id": "img_02",
            "sha256": "b" * 64,
        }
    ]
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    validate_evidence_context(case, run, [evidence])


def test_evidence_context_rejects_missing_comment_target(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    valid_evidence_data["localization"].update(
        {
            "target_type": "comment",
            "target_id": "comment_cluster",
            "coordinate_space": None,
            "mask_artifact_id": None,
            "text_span": None,
            "comment_ids": ["c_missing"],
        }
    )
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    with pytest.raises(ReferenceValidationError, match="c_missing"):
        validate_evidence_context(case, run, [evidence])


def test_evidence_context_rejects_duplicate_evidence_ids(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    with pytest.raises(ReferenceValidationError, match="duplicate"):
        validate_evidence_context(case, run, [evidence, evidence.model_copy(deep=True)])


@pytest.mark.parametrize("field", ["source_target_id", "reference_target_id"])
def test_evidence_context_rejects_missing_align_image(
    valid_case_data: dict[str, Any],
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
    field: str,
) -> None:
    valid_evidence_data["localization"]["transform_chain"] = [
        {
            "operation": "align",
            "method": "similarity",
            "source_target_id": "img_01",
            "reference_target_id": "img_02",
            "matrix": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0],
            "output_size": {"width": 640, "height": 480},
            "interpolation": "bilinear",
            "border_mode": "reflect",
            "border_fill": None,
        }
    ]
    valid_evidence_data["localization"]["transform_chain"][0][field] = "missing"
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)

    with pytest.raises(ReferenceValidationError, match="missing"):
        validate_evidence_context(case, run, [evidence])


def test_report_rejects_missing_evidence_reference(
    valid_report_data: dict[str, Any],
) -> None:
    report = Report.model_validate(valid_report_data)

    with pytest.raises(ReferenceValidationError, match="EV_IMG_003"):
        validate_report_references(report, [])


@pytest.mark.parametrize("field", ["case_id", "run_id"])
def test_report_rejects_evidence_from_wrong_context(
    valid_evidence_data: dict[str, Any],
    valid_report_data: dict[str, Any],
    field: str,
) -> None:
    valid_evidence_data[field] = "other_id"
    evidence = Evidence.model_validate(valid_evidence_data)
    report = Report.model_validate(valid_report_data)

    with pytest.raises(ReferenceValidationError, match="EV_IMG_003"):
        validate_report_references(report, [evidence])


def test_run_rejects_missing_output_evidence(
    valid_run_data: dict[str, Any],
) -> None:
    run = Run.model_validate(valid_run_data)

    with pytest.raises(ReferenceValidationError, match="EV_IMG_003"):
        validate_run_evidence_references(run, [])


def test_run_rejects_output_evidence_from_another_run(
    valid_evidence_data: dict[str, Any],
    valid_run_data: dict[str, Any],
) -> None:
    evidence_data = deepcopy(valid_evidence_data)
    evidence_data["run_id"] = "other_run"
    evidence = Evidence.model_validate(evidence_data)
    run = Run.model_validate(valid_run_data)

    with pytest.raises(ReferenceValidationError, match="EV_IMG_003"):
        validate_run_evidence_references(run, [evidence])
