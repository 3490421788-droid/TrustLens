"""Evaluate contract reliability and formal-metric readiness without overclaiming."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

from src.schemas import (
    Case,
    DatasetManifest,
    Evidence,
    Report,
    Run,
    validate_evidence_context,
    validate_report_references,
    validate_run_evidence_references,
)

from .ground_truth_validation import validate_ground_truth_dataset


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_manifest(path: Path) -> tuple[DatasetManifest, ...]:
    records: list[DatasetManifest] = []
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            records.append(DatasetManifest.model_validate_json(line))
        except Exception as error:
            raise ValueError(f"invalid manifest line {line_number}: {error}") from error
    if not records:
        raise ValueError("dataset manifest must contain at least one record")
    return tuple(records)


def _count(values: Iterable[str]) -> dict[str, int]:
    return dict(sorted(Counter(values).items()))


def _gate(status: str, reason: str, requirements: list[str]) -> dict[str, object]:
    return {"status": status, "reason": reason, "requirements": requirements}


def _dataset_summary(
    manifest_path: Path, dataset_root: Path
) -> tuple[dict[str, object], dict[str, object]]:
    records = _load_manifest(manifest_path)
    labels = _count(record.ground_truth_label for record in records)
    sources = _count(record.source_type for record in records)
    splits = _count(record.split.value for record in records)
    groups_by_split: dict[str, set[str]] = defaultdict(set)
    for record in records:
        groups_by_split[record.split.value].add(record.group_id)
    leaked_groups = sorted(
        group
        for group in {record.group_id for record in records}
        if sum(group in groups for groups in groups_by_split.values()) > 1
    )

    mask_annotations = 0
    weak_masks = 0
    pixel_gold_masks = 0
    pending_mask_reviews = 0
    missing_mask_metadata: list[str] = []
    for record in records:
        for mask_path_value in record.image_mask_paths:
            mask_annotations += 1
            mask_path = dataset_root / mask_path_value
            meta_path = mask_path.with_suffix(".meta.json")
            if not meta_path.is_file():
                missing_mask_metadata.append(mask_path_value)
                continue
            metadata = _load_json(meta_path)
            if not isinstance(metadata, dict):
                missing_mask_metadata.append(mask_path_value)
                continue
            annotation_type = metadata.get("annotation_type")
            if annotation_type == "weak_polygon_v1":
                weak_masks += 1
            if (
                annotation_type in {"pixel_gold_v1", "pixel_gold_mask_v1"}
                and metadata.get("review_status") == "approved"
            ):
                pixel_gold_masks += 1
            if metadata.get("review_status") != "approved":
                pending_mask_reviews += 1

    all_synthetic = all("synthetic" in record.source_type for record in records)
    has_two_classes = {"normal", "manipulated"}.issubset(labels)
    has_train_and_test = "train" in splits and "test" in splits
    gates: dict[str, object] = {
        "case_classification_metrics": _gate(
            "blocked",
            "Manifest 标签不等于经独立审核的正式评测金标准。",
            [
                "获批 EvaluationGroundTruth",
                "normal/manipulated 均出现在独立 test",
                "group_id 不跨切分",
            ],
        ),
        "pixel_localization_metrics": _gate(
            "blocked",
            "仅逐像素金标准掩码可用于 Pixel IoU/F1；weak_polygon 明确排除。",
            ["经独立审核的逐像素金标准掩码", "掩码与目标图尺寸及哈希闭合"],
        ),
        "domain_generalization_claim": _gate(
            "blocked",
            "全合成 smoke 数据不能支持自然真实美妆内容的泛化结论。"
            if all_synthetic
            else "真实或混合来源材料仍需来源隔离的获批独立 test，不能仅凭入库支持泛化结论。",
            ["合法授权的真实域样本", "来源隔离的独立 test 切分"],
        ),
        "claim_verification_accuracy": _gate(
            "blocked",
            "现有 manifest 未定义逐 Claim 的可核验结论与依据金标准。",
            ["逐 Claim 标签", "依据文档版本", "证据关系人工复核"],
        ),
        "comment_authenticity_accuracy": _gate(
            "blocked",
            "缺少获批真实评论及账号行为金标准，不能发布评论真实性准确率。",
            ["合法授权的真实评论簇", "账号行为特征", "独立人工复核"],
        ),
    }
    summary = {
        "sample_count": len(records),
        "labels": labels,
        "sources": sources,
        "splits": splits,
        "data_versions": _count(record.data_version for record in records),
        "group_count": len({record.group_id for record in records}),
        "group_split_leakage": leaked_groups,
        "mask_annotation_count": mask_annotations,
        "weak_mask_count": weak_masks,
        "pixel_gold_mask_count": pixel_gold_masks,
        "pending_mask_review_count": pending_mask_reviews,
        "missing_mask_metadata": sorted(missing_mask_metadata),
        "has_two_classes": has_two_classes,
        "has_train_and_test": has_train_and_test,
        "all_sources_synthetic": all_synthetic,
    }
    return summary, gates


def _unlock_validated_metric_gates(
    gates: dict[str, object], ground_truth_report: dict[str, object]
) -> None:
    if ground_truth_report.get("status") != "passed":
        return
    inputs = ground_truth_report.get("formal_metric_inputs")
    if not isinstance(inputs, dict):
        return

    gold_test = inputs.get("gold_test_case_labels", {})
    if isinstance(gold_test, dict) and {"normal", "manipulated"}.issubset(gold_test):
        gates["case_classification_metrics"] = _gate(
            "ready",
            "获批金标准在独立 test 中同时包含 normal 与 manipulated。",
            ["仍需报告样本量、类别分布、置信区间和模型阈值版本"],
        )
    pixel_count = inputs.get("test_pixel_gold_mask_count")
    if isinstance(pixel_count, int) and pixel_count > 0:
        gates["pixel_localization_metrics"] = _gate(
            "ready",
            "独立 test 中存在经批准且哈希闭合的 pixel_gold_v1 掩码。",
            ["分别报告样本级与宏平均 Pixel IoU/F1"],
        )
    claim_count = inputs.get("test_claim_label_count")
    if isinstance(claim_count, int) and claim_count > 0:
        gates["claim_verification_accuracy"] = _gate(
            "ready",
            "独立 test 中存在经批准的逐 Claim 金标准。",
            ["按 supported/contradicted/not_verifiable 分层报告"],
        )
    comment_count = inputs.get("real_test_comment_cluster_count")
    if isinstance(comment_count, int) and comment_count > 0:
        gates["comment_authenticity_accuracy"] = _gate(
            "ready",
            "真实域独立 test 中存在含账号行为依据的获批评论簇标签。",
            ["按簇评测，不把单条语义相似度当真实性标签"],
        )


def _snapshot_summary(
    snapshot_path: Path, artifact_root: Path, case: Case
) -> dict[str, object]:
    payload = _load_json(snapshot_path)
    if not isinstance(payload, dict):
        raise TypeError(f"snapshot must be a JSON object: {snapshot_path}")
    run = Run.model_validate(payload.get("run"))
    evidence = tuple(
        Evidence.model_validate(item) for item in payload.get("evidence", [])
    )
    report = Report.model_validate(payload.get("report"))
    if payload.get("case_id") != run.case_id:
        raise ValueError("snapshot case_id does not match run.case_id")
    if report.run_id != run.run_id or report.case_id != run.case_id:
        raise ValueError("report does not belong to snapshot run")
    if run.report_id != report.report_id:
        raise ValueError("run.report_id does not match snapshot report.report_id")
    validate_evidence_context(case, run, evidence)
    validate_run_evidence_references(run, evidence)
    validate_report_references(report, evidence)

    evidence_ids = {item.evidence_id for item in evidence}
    module_evidence_ids = {
        evidence_id
        for module in run.modules
        for evidence_id in module.output_evidence_ids
    }
    if evidence_ids != module_evidence_ids:
        missing = sorted(module_evidence_ids - evidence_ids)
        orphaned = sorted(evidence_ids - module_evidence_ids)
        raise ValueError(
            "snapshot evidence/module output mismatch: "
            f"missing={missing}, orphaned={orphaned}"
        )

    artifact_count = 0
    missing_artifacts: list[str] = []
    mismatched_artifacts: list[str] = []
    for item in evidence:
        for artifact in item.provenance.artifacts:
            artifact_count += 1
            path = artifact_root / artifact.path
            if not path.is_file():
                missing_artifacts.append(artifact.path)
            elif _sha256_file(path) != artifact.sha256:
                mismatched_artifacts.append(artifact.path)

    statuses = _count(module.status.value for module in run.modules)
    module_durations = {
        module.module_name: module.duration_ms for module in run.modules
    }
    return {
        "snapshot_path": str(snapshot_path),
        "case_id": run.case_id,
        "run_id": run.run_id,
        "run_status": run.status.value,
        "runtime_profile": run.runtime_profile.value,
        "duration_ms": run.duration_ms,
        "module_count": len(run.modules),
        "module_statuses": statuses,
        "module_durations_ms": module_durations,
        "fallback_module_count": sum(module.fallback_used for module in run.modules),
        "evidence_count": len(evidence),
        "evidence_dimensions": _count(item.dimension for item in evidence),
        "evidence_producers": _count(item.producer.model_name for item in evidence),
        "evidence_relations": _count(item.relation.status.value for item in evidence),
        "artifact_count": artifact_count,
        "artifact_integrity": {
            "status": (
                "passed"
                if not missing_artifacts and not mismatched_artifacts
                else "failed"
            ),
            "missing": sorted(missing_artifacts),
            "sha256_mismatch": sorted(mismatched_artifacts),
        },
        "report_verdict": report.overall.verdict.value,
        "report_risk_score": report.overall.risk_score,
        "report_evidence_sufficiency": report.overall.evidence_sufficiency.value,
        "contract_and_reference_validation": "passed",
    }


def build_evaluation_report(
    *,
    manifest_path: Path,
    dataset_root: Path,
    snapshot_paths: tuple[Path, ...],
    artifact_root: Path,
    ground_truth_path: Path | None = None,
) -> dict[str, object]:
    """Build a transparent readiness report and engineering smoke metrics."""

    dataset, metric_gates = _dataset_summary(manifest_path, dataset_root)
    ground_truth_report: dict[str, object] | None = None
    if ground_truth_path is not None:
        ground_truth_report = validate_ground_truth_dataset(
            ground_truth_path=ground_truth_path,
            manifest_path=manifest_path,
            dataset_root=dataset_root,
        )
        _unlock_validated_metric_gates(metric_gates, ground_truth_report)
    manifest_records = _load_manifest(manifest_path)
    records_by_sample_id = {record.sample_id: record for record in manifest_records}
    if len(records_by_sample_id) != len(manifest_records):
        raise ValueError("dataset manifest contains duplicate sample_id values")
    cases_by_sample_id: dict[str, Case] = {}
    for sample_id, record in records_by_sample_id.items():
        case_path = dataset_root / record.case_path
        case = Case.model_validate_json(case_path.read_text(encoding="utf-8"))
        if case.case_id != sample_id:
            raise ValueError(
                f"manifest sample_id {sample_id} does not match case_id {case.case_id}"
            )
        cases_by_sample_id[sample_id] = case

    snapshot_inputs: list[tuple[Path, Case]] = []
    for snapshot_path in snapshot_paths:
        payload = _load_json(snapshot_path)
        if not isinstance(payload, dict):
            raise TypeError(f"snapshot must be a JSON object: {snapshot_path}")
        case_id = payload.get("case_id")
        snapshot_case = (
            cases_by_sample_id.get(case_id) if isinstance(case_id, str) else None
        )
        if snapshot_case is None:
            raise ValueError(f"snapshot case_id is absent from manifest: {case_id}")
        snapshot_inputs.append((snapshot_path, snapshot_case))
    snapshots = [
        _snapshot_summary(snapshot_path, artifact_root, case)
        for snapshot_path, case in snapshot_inputs
    ]
    reliability_passed = all(
        snapshot["contract_and_reference_validation"] == "passed"
        and snapshot["artifact_integrity"]["status"] == "passed"  # type: ignore[index]
        for snapshot in snapshots
    )
    return {
        "schema_version": "evaluation_readiness_1.0",
        "scope": "engineering_reliability_and_metric_readiness",
        "dataset": dataset,
        "pipeline_snapshots": snapshots,
        "engineering_reliability": {
            "status": "passed" if reliability_passed else "failed",
            "snapshot_count": len(snapshots),
            "note": "该结果仅证明合同、引用和附件闭合，不是检测准确率。",
        },
        "formal_metric_gates": metric_gates,
        "ground_truth_validation": ground_truth_report,
        "reported_detection_accuracy": None,
        "reported_pixel_iou": None,
        "limitations": [
            "smoke 数据不能替代正式盲测集。",
            "未校准模型排序分不能解释为真实概率。",
            "blocked 指标在标签条件满足前保持为空，不以弱标签估算。",
        ],
    }
