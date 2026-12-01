"""必须同时查看多个合同对象的引用一致性校验。"""

from __future__ import annotations

from collections.abc import Sequence

from .case import Case
from .common import TargetType
from .evidence import AlignStep, Evidence
from .report import Report
from .run import Run


class ReferenceValidationError(ValueError):
    """合同对象之间的 ID 或目标引用无效。"""


def _index_evidence(evidence_list: Sequence[Evidence]) -> dict[str, Evidence]:
    evidence_by_id: dict[str, Evidence] = {}
    for evidence in evidence_list:
        if evidence.evidence_id in evidence_by_id:
            raise ReferenceValidationError(
                f"duplicate evidence_id: {evidence.evidence_id}"
            )
        evidence_by_id[evidence.evidence_id] = evidence
    return evidence_by_id


def validate_evidence_context(
    case: Case,
    run: Run,
    evidence_list: Sequence[Evidence],
) -> None:
    """检查 Evidence 的 Case、Run 与定位目标。"""

    if run.case_id != case.case_id:
        raise ReferenceValidationError(
            f"run {run.run_id} belongs to case {run.case_id}, not {case.case_id}"
        )
    _index_evidence(evidence_list)
    images_by_id = {image.image_id: image for image in case.post.images}
    comment_ids = {comment.comment_id for comment in case.comments}

    for evidence in evidence_list:
        if evidence.case_id != case.case_id:
            raise ReferenceValidationError(
                f"evidence {evidence.evidence_id} belongs to case {evidence.case_id}"
            )
        if evidence.run_id != run.run_id:
            raise ReferenceValidationError(
                f"evidence {evidence.evidence_id} belongs to run {evidence.run_id}"
            )

        localization = evidence.localization
        if localization.target_type is TargetType.IMAGE:
            target_image = images_by_id.get(localization.target_id)
            if target_image is None:
                raise ReferenceValidationError(
                    f"evidence {evidence.evidence_id} references missing image "
                    f"{localization.target_id}"
                )
            if evidence.provenance.input_sha256 != target_image.sha256:
                raise ReferenceValidationError(
                    f"INPUT_HASH_MISMATCH: evidence {evidence.evidence_id} "
                    f"input hash does not match image {localization.target_id}"
                )
        elif localization.target_type is TargetType.COMMENT:
            missing = set(localization.comment_ids) - comment_ids
            if missing:
                missing_id = min(missing)
                raise ReferenceValidationError(
                    f"evidence {evidence.evidence_id} references missing comment "
                    f"{missing_id}"
                )
        elif localization.target_type is TargetType.TEXT:
            if localization.target_id != "post.content":
                raise ReferenceValidationError(
                    f"evidence {evidence.evidence_id} references unknown text target "
                    f"{localization.target_id}"
                )
            span = localization.text_span
            if span is None or span.end > len(case.post.content):
                raise ReferenceValidationError(
                    f"evidence {evidence.evidence_id} text span exceeds post.content"
                )

        for step in localization.transform_chain:
            if not isinstance(step, AlignStep):
                continue
            for target_id in (step.source_target_id, step.reference_target_id):
                if target_id not in images_by_id:
                    raise ReferenceValidationError(
                        f"evidence {evidence.evidence_id} align references missing image "
                        f"{target_id}"
                    )

        for source_ref in evidence.provenance.source_refs:
            if source_ref.target_type is not TargetType.IMAGE:
                continue
            source_image = images_by_id.get(source_ref.target_id)
            if source_image is None:
                raise ReferenceValidationError(
                    f"evidence {evidence.evidence_id} references missing image "
                    f"{source_ref.target_id} in source_refs"
                )
            if source_ref.sha256 != source_image.sha256:
                raise ReferenceValidationError(
                    f"INPUT_HASH_MISMATCH: evidence {evidence.evidence_id} "
                    f"source hash does not match image {source_ref.target_id}"
                )


def validate_report_references(
    report: Report,
    evidence_list: Sequence[Evidence],
) -> None:
    """检查 Report 引用的 Evidence 存在且属于同一上下文。"""

    evidence_by_id = _index_evidence(evidence_list)
    referenced_ids = set(report.supporting_evidence_ids)
    referenced_ids.update(report.conflicting_evidence_ids)
    for dimension in report.dimensions:
        referenced_ids.update(dimension.evidence_ids)

    for evidence_id in sorted(referenced_ids):
        evidence = evidence_by_id.get(evidence_id)
        if evidence is None:
            raise ReferenceValidationError(
                f"report {report.report_id} references missing evidence {evidence_id}"
            )
        if evidence.case_id != report.case_id or evidence.run_id != report.run_id:
            raise ReferenceValidationError(
                f"evidence {evidence_id} does not belong to report "
                f"{report.case_id}/{report.run_id}"
            )


def validate_run_evidence_references(
    run: Run,
    evidence_list: Sequence[Evidence],
) -> None:
    """检查模块输出 Evidence 存在且属于当前 Run。"""

    evidence_by_id = _index_evidence(evidence_list)
    for module in run.modules:
        for evidence_id in module.output_evidence_ids:
            evidence = evidence_by_id.get(evidence_id)
            if evidence is None:
                raise ReferenceValidationError(
                    f"module {module.module_name} references missing evidence {evidence_id}"
                )
            if evidence.run_id != run.run_id or evidence.case_id != run.case_id:
                raise ReferenceValidationError(
                    f"evidence {evidence_id} does not belong to run "
                    f"{run.case_id}/{run.run_id}"
                )
