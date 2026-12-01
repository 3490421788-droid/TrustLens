"""Validate formal evaluation labels against dataset contracts and files."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from src.schemas import (
    Case,
    DatasetManifest,
    EvaluationGroundTruth,
    validate_evaluation_ground_truth_context,
)


def _sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_jsonl(
    path: Path, model: type[DatasetManifest | EvaluationGroundTruth]
) -> list[object]:
    records: list[object] = []
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue
        try:
            records.append(model.model_validate_json(line))
        except Exception as error:
            raise ValueError(
                f"invalid {path.name} line {line_number}: {error}"
            ) from error
    return records


def validate_ground_truth_dataset(
    *, ground_truth_path: Path, manifest_path: Path, dataset_root: Path
) -> dict[str, object]:
    """Return a machine-readable acceptance report for formal labels."""

    errors: list[str] = []
    try:
        manifests = [
            item
            for item in _load_jsonl(manifest_path, DatasetManifest)
            if isinstance(item, DatasetManifest)
        ]
        annotations = [
            item
            for item in _load_jsonl(ground_truth_path, EvaluationGroundTruth)
            if isinstance(item, EvaluationGroundTruth)
        ]
    except (OSError, ValueError) as error:
        return {
            "schema_version": "ground_truth_validation_1.0",
            "status": "failed",
            "errors": [str(error)],
        }
    manifests_by_id = {item.sample_id: item for item in manifests}
    annotations_by_id = {item.sample_id: item for item in annotations}
    if len(manifests_by_id) != len(manifests):
        errors.append("manifest contains duplicate sample_id values")
    if len(annotations_by_id) != len(annotations):
        errors.append("ground truth contains duplicate sample_id values")

    approved = 0
    gold_cases: Counter[str] = Counter()
    gold_test_cases: Counter[str] = Counter()
    real_gold_test_cases: Counter[str] = Counter()
    pixel_gold_masks = 0
    test_pixel_gold_masks = 0
    claim_labels = 0
    test_claim_labels = 0
    comment_cluster_labels = 0
    real_test_comment_cluster_labels = 0
    for sample_id, annotation in annotations_by_id.items():
        manifest = manifests_by_id.get(sample_id)
        if manifest is None:
            errors.append(f"{sample_id}: absent from dataset manifest")
            continue
        case_path = dataset_root / manifest.case_path
        try:
            case = Case.model_validate_json(case_path.read_text(encoding="utf-8"))
            validate_evaluation_ground_truth_context(annotation, manifest, case)
        except (OSError, ValueError) as error:
            errors.append(f"{sample_id}: {error}")
            continue
        error_count_before_masks = len(errors)
        for mask in annotation.masks:
            path = dataset_root / mask.mask_path
            if not path.is_file():
                errors.append(f"{sample_id}: mask file is missing: {mask.mask_path}")
            elif _sha256_file(path) != mask.mask_sha256:
                errors.append(f"{sample_id}: mask SHA-256 mismatch: {mask.mask_path}")
        if len(errors) != error_count_before_masks:
            continue
        if annotation.review.status != "approved":
            continue
        approved += 1
        if (
            annotation.case_label_quality == "gold"
            and annotation.case_label != "indeterminate"
        ):
            gold_cases[annotation.case_label] += 1
            if manifest.split.value in {"test", "blind_test"}:
                gold_test_cases[annotation.case_label] += 1
                if annotation.source_domain == "real":
                    real_gold_test_cases[annotation.case_label] += 1
        sample_pixel_gold_masks = sum(
            mask.annotation_type == "pixel_gold_v1" for mask in annotation.masks
        )
        pixel_gold_masks += sample_pixel_gold_masks
        sample_claim_labels = len(annotation.claims)
        claim_labels += sample_claim_labels
        sample_comment_labels = sum(
            cluster.verdict != "indeterminate"
            for cluster in annotation.comment_clusters
        )
        comment_cluster_labels += sample_comment_labels
        if manifest.split.value in {"test", "blind_test"}:
            test_pixel_gold_masks += sample_pixel_gold_masks
            test_claim_labels += sample_claim_labels
            if annotation.source_domain == "real":
                real_test_comment_cluster_labels += sample_comment_labels

    return {
        "schema_version": "ground_truth_validation_1.0",
        "status": "passed" if not errors else "failed",
        "manifest_sample_count": len(manifests),
        "annotation_count": len(annotations),
        "approved_annotation_count": approved,
        "formal_metric_inputs": {
            "gold_case_labels": dict(sorted(gold_cases.items())),
            "gold_test_case_labels": dict(sorted(gold_test_cases.items())),
            "real_gold_test_case_labels": dict(sorted(real_gold_test_cases.items())),
            "pixel_gold_mask_count": pixel_gold_masks,
            "test_pixel_gold_mask_count": test_pixel_gold_masks,
            "claim_label_count": claim_labels,
            "test_claim_label_count": test_claim_labels,
            "non_indeterminate_comment_cluster_count": comment_cluster_labels,
            "real_test_comment_cluster_count": real_test_comment_cluster_labels,
        },
        "errors": errors,
        "note": "数量只表示合同与文件门禁通过，不自动证明样本规模或分布充分。",
    }
