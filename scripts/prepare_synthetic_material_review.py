"""Freeze synthetic candidate assets for independent review, never formal admission."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.schemas import Case, DatasetManifest
from src.schemas.evaluation_ground_truth import EvaluationGroundTruth
from src.source_quarantine import is_quarantined_image


def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def encoded(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode()


def contained(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("INPUT_PATH_ESCAPED")
    return path


def remap_manifest(record: DatasetManifest) -> DatasetManifest:
    """Build a schema-valid review projection, not an approved dataset row."""
    parent = Path(record.case_path).parent
    masks = []
    for value in record.image_mask_paths:
        try:
            relative = Path(value).relative_to(parent).as_posix()
        except ValueError as error:
            raise ValueError("MASK_OUTSIDE_CASE") from error
        masks.append(f"cases/{record.sample_id}/{relative}")
    values = record.model_dump(mode="json")
    values.update(
        case_path=f"cases/{record.sample_id}/case.json",
        image_mask_paths=masks,
        ground_truth_label="indeterminate",
        text_spans=[],
        comment_cluster_labels={},
        split="train",
    )
    return DatasetManifest.model_validate(values)


def blind_candidate_content(content: str) -> str:
    """Remove only known production wrappers; preserve claims, reject drift."""
    patterns = (
        r"【全合成评论测试帖】分享一款虚构无品牌产品，场景为(.+)。正文只描述素材，不代表任何真实购买或功效结论。",
        r"【全合成操纵帖】素材展示(.+)。测试宣传语：(.+)。该内容仅用于TrustLens鉴伪测试。",
        r"【全合成控制帖】素材展示(.+)。(使用感和实际效果因条件而异，目前没有充分证据支持确定性结论)。",
        r"【全合成观察样本】这是一个虚构的护肤产品，场景为(.+)。本帖只描述素材，不作任何真实功效结论。",
        r"【全合成测试】素材展示(.+)。伪造宣传语：(.+)。本内容仅用于TrustLens鉴伪测试。",
        r"【全合成克制测试】素材展示(.+)。使用感和实际效果可能存在差异，目前没有充分证据支持确定性结论。",
    )
    for pattern in patterns:
        match = re.fullmatch(pattern, content)
        if match:
            scene = match.group(1).replace("fictional adult", "adult")
            result = f"图中展示{scene}。"
            if len(match.groups()) == 2:
                result += (
                    f"{match.group(2)}。"
                    if "控制帖" in pattern
                    else f"宣传表述：{match.group(2)}。"
                )
            if len(match.groups()) == 1 and "克制" in pattern:
                result += (
                    "使用感和实际效果可能存在差异，目前没有充分证据支持确定性结论。"
                )
            return result
    raise ValueError("BLIND_CONTENT_PATTERN_UNKNOWN: requires manual review")


def prepare(
    pool: Path, output: Path, *, blind_candidate: bool = False
) -> dict[str, object]:
    pool, output = pool.resolve(), output.resolve()
    archive_path = output.with_suffix(".zip")
    if output.exists() or archive_path.exists():
        raise FileExistsError("OUTPUT_EXISTS: use a new review version")
    if output.is_relative_to(pool) or pool.is_relative_to(output):
        raise ValueError("OUTPUT_SOURCE_OVERLAP")
    manifest_bytes = (pool / "selected_manifest.jsonl").read_bytes()
    records = [
        DatasetManifest.model_validate_json(line)
        for line in manifest_bytes.splitlines()
        if line.strip()
    ]
    ids = [record.sample_id for record in records]
    if len(records) != 22 or len(set(ids)) != 22:
        raise ValueError("EXPECTED_22_UNIQUE_SELECTED_CASES")
    payloads: dict[str, bytes] = {"historical_selected_manifest.jsonl": manifest_bytes}
    drafts: list[dict[str, object]] = []
    index: list[dict[str, object]] = []
    image_count = 0
    mask_count = 0
    comment_count = 0
    candidate_manifests: list[DatasetManifest] = []
    for record in records:
        if record.source_type != "team_created_fully_synthetic":
            raise ValueError("NON_SYNTHETIC_SOURCE_REJECTED")
        case_path = contained(pool, record.case_path)
        case_bytes = case_path.read_bytes()
        case = Case.model_validate_json(case_bytes)
        if case.case_id != record.sample_id or case.source_type != record.source_type:
            raise ValueError("CASE_MANIFEST_IDENTITY_MISMATCH")
        source_case_sha = sha256(case_bytes)
        if blind_candidate:
            values = case.model_dump(mode="json")
            values["post"]["content"] = blind_candidate_content(case.post.content)
            case = Case.model_validate(values)
            case_bytes = encoded(case.model_dump(mode="json"))
        candidate_manifests.append(remap_manifest(record))
        prefix = f"cases/{record.sample_id}"
        payloads[f"{prefix}/case.json"] = case_bytes
        payloads[f"{prefix}/content.txt"] = (case.post.content + "\n").encode()
        payloads[f"{prefix}/comments.json"] = encoded(
            [row.model_dump(mode="json") for row in case.comments]
        )
        comment_count += len(case.comments)
        for image in case.post.images:
            data = contained(case_path.parent, image.path).read_bytes()
            actual = sha256(data)
            if actual != image.sha256 or is_quarantined_image(actual):
                raise ValueError("IMAGE_HASH_INVALID_OR_QUARANTINED")
            payloads[f"{prefix}/{image.path}"] = data
            image_count += 1
        for relative in record.image_mask_paths:
            path = contained(pool, relative)
            mask_relative = path.relative_to(case_path.parent).as_posix()
            payloads[f"{prefix}/{mask_relative}"] = path.read_bytes()
            meta_path = path.with_suffix(".meta.json")
            meta_bytes = meta_path.read_bytes()
            meta = json.loads(meta_bytes)
            if meta["mask_sha256"] != sha256(payloads[f"{prefix}/{mask_relative}"]):
                raise ValueError("MASK_HASH_MISMATCH")
            payloads[
                f"{prefix}/{meta_path.relative_to(case_path.parent).as_posix()}"
            ] = meta_bytes
            mask_count += 1
        draft = EvaluationGroundTruth.model_validate(
            {
                "schema_version": "1.0",
                "sample_id": record.sample_id,
                "dataset_version": record.data_version,
                "source_domain": "synthetic",
                "case_label": "indeterminate",
                "case_label_quality": "weak",
                "review": {
                    "status": "draft",
                    "created_by_role": "member_b",
                    "reviewed_by_roles": [],
                    "approved_at": None,
                },
                "masks": [],
                "claims": [],
                "comment_clusters": [],
                "limitations": [
                    "Independent labels and permission review pending; historical labels are proposals only.",
                    (
                        "Production wrappers removed; independent semantic review and blind split freeze still pending."
                        if blind_candidate
                        else "Explicit synthetic/forgery wording makes current content unsuitable for blind evaluation."
                    ),
                    "Mask production metadata is not independent pixel-gold approval.",
                ],
            }
        )
        drafts.append(draft.model_dump(mode="json"))
        index.append(
            {
                "sample_id": record.sample_id,
                "group_id": record.group_id,
                "case_sha256": sha256(case_bytes),
                "source_case_sha256": source_case_sha,
                "content_rewritten": blind_candidate,
                "blind_evaluation_approved": False,
                "proposed_label": record.ground_truth_label,
                "forgery_type": list(record.forgery_type),
                "historical_split": record.split,
                "split": None,
                "split_frozen": False,
                "formal_admission": False,
                "permission_status": "pending_review",
            }
        )
        payloads[f"{prefix}/REVIEW.md"] = (
            f"# {record.sample_id}：独立审核单\n\n"
            f"来源：{record.source_url_or_generation_source}\n\n"
            f"生成/编辑：{record.generator_or_editor}\n\n"
            f"制作步骤：{'; '.join(record.forgery_steps)}\n\n"
            f"历史拟定标签：{record.ground_truth_label}；未独立批准。\n\n"
            "请检查图文对应、伪造方法、标签与依据、评论行为依据、掩码目标及范围、许可与展示用途。\n\n"
            "审核结论：待填写\n\n标签依据：待填写\n\n许可依据与允许用途：待填写\n\n"
            "独立审核人：待填写\n\n含时区审核时间：待填写\n\n"
            f"正文去提示候选：{blind_candidate}；仍需独立语义审核，不得把历史split当本包已冻结切分。\n"
        ).encode()
    payloads["admission_index.json"] = encoded(index)
    payloads["candidate_manifest_DRAFT.jsonl"] = b"".join(
        (item.model_dump_json() + "\n").encode() for item in candidate_manifests
    )
    payloads["evaluation_ground_truth_DRAFT.jsonl"] = b"".join(
        (json.dumps(draft, ensure_ascii=False) + "\n").encode() for draft in drafts
    )
    payloads["README.md"] = (
        "# 22例合成正式素材准入待审包\n\n"
        "这是正式素材的审核准备包，不是获批准的正式提交包。全部虚构合成，不含小红书或京东原图。\n\n"
        "historical_selected_manifest.jsonl保留历史标签与split，仅供追溯；"
        "candidate_manifest_DRAFT.jsonl使用实际cases路径及indeterminate标签，train只是统一占位，不是冻结或训练许可。"
        "本包有效状态为admission_index中的未冻结/未准入。DRAFT标签为indeterminate/weak，"
        "不支持正式指标。逐例填写REVIEW.md后须独立审核、许可核实并重新校验版本哈希。\n\n"
        "掩码原生产说明只供审阅，未升级为独立像素金标准。"
        f"正文去提示候选：{blind_candidate}；盲测仍需独立语义审核、全字段泄漏检查与冻结。"
        "历史文件、sample_id、REVIEW和制作元数据不得作为盲测模型输入；本包不是安全盲测运行入口。\n"
    ).encode()
    receipt = {
        "schema_version": "synthetic_material_review_v2",
        "blind_content_candidate": blind_candidate,
        "blind_evaluation_approved": False,
        "case_count": 22,
        "image_count": image_count,
        "mask_count": mask_count,
        "comment_count": comment_count,
        "formal_new_cases": 0,
        "split_frozen": False,
        "source_manifest_sha256": sha256(manifest_bytes),
        "files": {
            name: {"size_bytes": len(data), "sha256": sha256(data)}
            for name, data in payloads.items()
        },
    }
    payloads["receipt.json"] = encoded(receipt)
    # Validate/freeze all inputs before publishing a new, non-overwriting review snapshot.
    output.mkdir(parents=True)
    for name, data in payloads.items():
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)
        if destination.read_bytes() != data:
            raise ValueError("OUTPUT_READBACK_MISMATCH")
    with zipfile.ZipFile(
        archive_path, "x", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for name, data in sorted(payloads.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(payloads):
            raise ValueError("ZIP_INTEGRITY_FAILED")
        if any(archive.read(name) != data for name, data in payloads.items()):
            raise ValueError("ZIP_PAYLOAD_MISMATCH")
    return {
        "output": str(output),
        "archive": str(archive_path),
        "archive_size": archive_path.stat().st_size,
        "archive_sha256": sha256(archive_path.read_bytes()),
        "case_count": 22,
        "image_count": image_count,
        "mask_count": mask_count,
        "comment_count": comment_count,
        "zip_members": len(payloads),
        "formal_new_cases": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--blind-candidate", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(args.pool, args.output, blind_candidate=args.blind_candidate),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
