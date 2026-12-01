"""Build the twelve versioned TrustLens smoke Cases from synthetic pairs."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if __package__ in {None, ""} and str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SCHEMA_VERSION = "1.0"
DATA_VERSION = "smoke_v1"
FIXED_INGESTED_AT = "2026-08-06T10:00:00+08:00"


@dataclass(frozen=True)
class SmokeCaseSpec:
    case_id: str
    pair_id: str
    scenario: str
    claim: str
    forgery_types: tuple[str, ...]
    changed_regions: tuple[str, ...]
    polygons: tuple[tuple[tuple[float, float], ...], ...]


SMOKE_CASE_SPECS = (
    SmokeCaseSpec(
        "case_smoke_001",
        "pair_001",
        "痘痘消除与磨皮",
        "连续使用7天，痘痘和粗糙纹理明显消失",
        ("acne_removal", "skin_smoothing", "before_after_claim"),
        ("face_skin",),
        (((0.25, 0.18), (0.75, 0.18), (0.80, 0.64), (0.50, 0.76), (0.20, 0.64)),),
    ),
    SmokeCaseSpec(
        "case_smoke_002",
        "pair_004",
        "皱纹与法令纹弱化",
        "使用后额头、眼周和法令纹均明显减淡",
        ("wrinkle_reduction", "skin_smoothing", "before_after_claim"),
        ("forehead", "eye_area", "nasolabial_fold"),
        (((0.23, 0.15), (0.78, 0.15), (0.82, 0.67), (0.50, 0.78), (0.20, 0.62)),),
    ),
    SmokeCaseSpec(
        "case_smoke_003",
        "pair_005",
        "黑眼圈与眼袋弱化",
        "一次护理后黑眼圈和眼袋几乎完全消失",
        ("dark_circle_reduction", "under_eye_edit", "before_after_claim"),
        ("left_eye", "right_eye"),
        (
            ((0.22, 0.28), (0.48, 0.27), (0.48, 0.43), (0.20, 0.43)),
            ((0.52, 0.27), (0.79, 0.28), (0.81, 0.43), (0.52, 0.43)),
        ),
    ),
    SmokeCaseSpec(
        "case_smoke_004",
        "pair_006",
        "光照与曝光误导",
        "同一产品使用后肤色明显提亮且更健康",
        ("lighting_change", "exposure_change", "comparability_risk"),
        ("full_image_illumination",),
        (((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)),),
    ),
    SmokeCaseSpec(
        "case_smoke_005",
        "pair_008",
        "泛红与敏感斑驳消除",
        "涂抹后双颊泛红和敏感斑驳立即消退",
        ("redness_removal", "skin_tone_edit", "before_after_claim"),
        ("cheeks",),
        (((0.18, 0.25), (0.80, 0.22), (0.82, 0.62), (0.52, 0.75), (0.18, 0.60)),),
    ),
    SmokeCaseSpec(
        "case_smoke_006",
        "pair_009",
        "产品标签虚假功效文字",
        "产品标签证明7天即可淡纹并达到98%有效",
        ("fabricated_label_text", "numeric_claim", "ocr_claim"),
        ("bottle_label", "numeric_badge"),
        (((0.34, 0.38), (0.68, 0.38), (0.69, 0.76), (0.33, 0.76)),),
    ),
    SmokeCaseSpec(
        "case_smoke_007",
        "pair_010",
        "虚构临床证明",
        "包装上的临床证明98%可以直接证明真实功效",
        ("fabricated_clinical_claim", "numeric_claim", "ocr_claim"),
        ("jar_label",),
        (((0.18, 0.43), (0.83, 0.43), (0.84, 0.72), (0.17, 0.72)),),
    ),
    SmokeCaseSpec(
        "case_smoke_008",
        "pair_011",
        "虚构专家背书",
        "画面中的白大褂人物和专家徽章构成专业推荐",
        ("fabricated_expert_endorsement", "person_insertion", "badge_insertion"),
        ("inserted_person", "expert_badge"),
        (((0.47, 0.00), (1.00, 0.00), (1.00, 1.00), (0.45, 1.00)),),
    ),
    SmokeCaseSpec(
        "case_smoke_009",
        "pair_012",
        "产品替换",
        "两张对比图展示的是同一套产品",
        ("product_replacement", "cross_image_inconsistency"),
        ("left_product",),
        (((0.08, 0.42), (0.52, 0.42), (0.52, 0.90), (0.08, 0.90)),),
    ),
    SmokeCaseSpec(
        "case_smoke_010",
        "pair_013",
        "手臂色斑与雀斑消除",
        "一次使用即可让手臂色斑和雀斑消失",
        ("freckle_removal", "arm_skin_edit", "before_after_claim"),
        ("forearm_skin",),
        (((0.18, 0.02), (0.74, 0.02), (0.88, 0.96), (0.20, 0.96)),),
    ),
    SmokeCaseSpec(
        "case_smoke_011",
        "pair_014",
        "下颌几何变形",
        "产品使用后下颌轮廓自然收窄并形成V脸",
        ("jaw_reshape", "geometric_edit", "before_after_claim"),
        ("jawline",),
        (((0.23, 0.42), (0.78, 0.42), (0.70, 0.75), (0.50, 0.84), (0.28, 0.75)),),
    ),
    SmokeCaseSpec(
        "case_smoke_012",
        "pair_015",
        "实验室与白大褂临床语境伪造",
        "白大褂和实验室场景证明产品经过临床验证",
        ("fabricated_clinical_context", "background_replacement", "clothing_edit"),
        ("background", "clothing"),
        (((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)),),
    ),
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def account_hash(case_id: str, label: str) -> str:
    digest = sha256_bytes(f"{case_id}:{label}:smoke_v1".encode())
    return f"sha256:{digest}"


def build_comments(spec: SmokeCaseSpec, case_index: int) -> list[dict[str, object]]:
    day = case_index + 1
    return [
        {
            "comment_id": "c001",
            "text": "看起来变化很明显，请问是否有原始拍摄条件和检测报告？",
            "timestamp": f"2026-08-{day:02d}T10:05:00+08:00",
            "rating": 4.0,
            "account_id_hash": account_hash(spec.case_id, "skeptical_reader"),
        },
        {
            "comment_id": "c002",
            "text": "效果太好了，已经准备下单。",
            "timestamp": f"2026-08-{day:02d}T10:08:00+08:00",
            "rating": 5.0,
            "account_id_hash": account_hash(spec.case_id, "promotional_reader"),
        },
    ]


def build_content(spec: SmokeCaseSpec) -> str:
    return (
        f"【全合成测试帖·{spec.scenario}】帖子宣称：{spec.claim}。"
        "配图为虚构对象的before/after素材，仅用于TrustLens内部联调，不代表真实产品功效。"
    )


def render_weak_mask(
    image_path: Path,
    output_path: Path,
    polygons: tuple[tuple[tuple[float, float], ...], ...],
) -> dict[str, object]:
    with Image.open(image_path) as source:
        width, height = source.size
    mask = Image.new("L", (width, height), color=0)
    drawing = ImageDraw.Draw(mask)
    pixel_polygons: list[list[list[int]]] = []
    for polygon in polygons:
        points = [
            (
                min(width - 1, max(0, round(x * (width - 1)))),
                min(height - 1, max(0, round(y * (height - 1)))),
            )
            for x, y in polygon
        ]
        drawing.polygon(points, fill=255)
        pixel_polygons.append([[x, y] for x, y in points])
    output_path.parent.mkdir(parents=True, exist_ok=False)
    mask.save(output_path, format="PNG", optimize=False)
    return {
        "width": width,
        "height": height,
        "polygons_px": pixel_polygons,
        "is_full_mask": mask.getextrema()[0] > 0,
    }


def write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def build_one_case(
    *,
    spec: SmokeCaseSpec,
    case_index: int,
    source_root: Path,
    cases_root: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    from src.schemas import Case, DatasetManifest

    source_pair = source_root / "pairs" / spec.pair_id
    baseline_source = source_pair / "baseline.png"
    manipulated_source = source_pair / "manipulated.png"
    if not baseline_source.is_file() or not manipulated_source.is_file():
        raise FileNotFoundError(f"missing source pair: {spec.pair_id}")

    case_dir = cases_root / spec.case_id
    images_dir = case_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=False)
    baseline_target = images_dir / "before.png"
    manipulated_target = images_dir / "after.png"
    shutil.copyfile(baseline_source, baseline_target)
    shutil.copyfile(manipulated_source, manipulated_target)
    baseline_hash = sha256_file(baseline_target)
    manipulated_hash = sha256_file(manipulated_target)

    content = build_content(spec)
    claim_start = content.index(spec.claim)
    claim_end = claim_start + len(spec.claim)
    mask_relative = f"cases/{spec.case_id}/annotations/changed_region_weak_mask.png"
    mask_path = cases_root / Path(mask_relative).relative_to("cases")
    mask_details = render_weak_mask(manipulated_target, mask_path, spec.polygons)
    mask_hash = sha256_file(mask_path)

    annotation_meta = {
        "schema_version": 1,
        "sample_id": spec.case_id,
        "target_image_id": "img_after",
        "target_image_sha256": manipulated_hash,
        "mask_path": "annotations/changed_region_weak_mask.png",
        "mask_sha256": mask_hash,
        "annotation_type": "weak_polygon_v1",
        "coordinate_space": "after_original_image_px",
        "changed_regions": list(spec.changed_regions),
        "polygons_normalized": spec.polygons,
        "polygons_px": mask_details["polygons_px"],
        "image_width": mask_details["width"],
        "image_height": mask_details["height"],
        "review_status": "pending_member_a_independent_review",
        "suitable_for": ["qualitative_localization", "adapter_smoke"],
        "not_suitable_for": ["pixel_iou", "pixel_f1", "training_gold_mask"],
        "limitations": [
            "区域由联系表视觉审阅后以宽松多边形圈定，不是逐像素金标准",
            "源图是全合成图片，不能用于自然真实图泛化结论",
        ],
    }
    if mask_details["is_full_mask"]:
        annotation_meta["annotation_type"] = "global_comparison_mask_v1"
        annotation_meta["suitable_for"] = [
            "global_comparability_review",
            "adapter_smoke",
        ]
        annotation_meta["not_suitable_for"] = [
            "pixel_iou",
            "pixel_f1",
            "training_gold_mask",
            "qualitative_localization",
        ]
        annotation_meta["limitations"].append(
            "全图比较掩码不提供局部篡改定位；仅用于全局可比性检查和接口冒烟"
        )
    write_json(
        mask_path.with_name("changed_region_weak_mask.meta.json"), annotation_meta
    )

    case_payload = {
        "schema_version": SCHEMA_VERSION,
        "case_id": spec.case_id,
        "source_type": "team_synthetic_pair",
        "post": {
            "content": content,
            "images": [
                {
                    "image_id": "img_before",
                    "path": "images/before.png",
                    "role": "before",
                    "sha256": baseline_hash,
                },
                {
                    "image_id": "img_after",
                    "path": "images/after.png",
                    "role": "after",
                    "sha256": manipulated_hash,
                },
            ],
        },
        "comments": build_comments(spec, case_index),
        "metadata": {
            "platform": "synthetic",
            "product_name": None,
            "ingested_at": FIXED_INGESTED_AT,
        },
    }
    case = Case.model_validate(case_payload)
    write_json(case_dir / "case.json", case.model_dump(mode="json"))

    manifest_payload = {
        "schema_version": SCHEMA_VERSION,
        "sample_id": spec.case_id,
        "case_path": f"cases/{spec.case_id}/case.json",
        "source_type": "self_created_fully_synthetic_pair",
        "source_url_or_generation_source": (
            f"OpenAI built-in image generation/editing, 2026-08-04, {spec.pair_id}"
        ),
        "license_or_permission": "team_internal_competition_use_pending_final_terms_review",
        "original_asset_sha256": [baseline_hash, manipulated_hash],
        "content_type": ["post", "before_after_images", "synthetic_comments"],
        "ground_truth_label": "manipulated",
        "forgery_type": list(spec.forgery_types),
        "forgery_steps": [
            f"生成全合成控制图并针对{spec.scenario}生成编辑后图",
            "由成员B按视觉变化区域绘制weak_polygon_v1宽松多边形掩码",
            "补充自写中文帖子和两条全合成评论用于合同联调",
        ],
        "text_spans": [
            {"start": claim_start, "end": claim_end, "label": "manipulated_claim"}
        ],
        "image_mask_paths": [mask_relative],
        "comment_cluster_labels": {
            "c001": "skeptical_request_for_evidence",
            "c002": "promotional_response",
        },
        "generator_or_editor": "openai_imagegen_plus_manual_weak_polygon_v1",
        "group_id": f"source_{spec.pair_id}",
        "split": "validation",
        "data_version": DATA_VERSION,
    }
    manifest = DatasetManifest.model_validate(manifest_payload)
    review_record = {
        "sample_id": spec.case_id,
        "pair_id": spec.pair_id,
        "annotation_meta_path": (
            f"cases/{spec.case_id}/annotations/changed_region_weak_mask.meta.json"
        ),
        "reviewer_required": "member_a",
        "review_status": "pending",
        "requested_checks": [
            "多边形是否覆盖主要变化区域",
            "是否存在明显漏标或过宽区域",
            "是否继续仅用于定性定位而不用于Pixel-IoU",
        ],
    }
    return manifest.model_dump(mode="json"), review_record


def build_smoke_cases(dataset_root: Path, source_root: Path) -> dict[str, object]:
    dataset_root = dataset_root.resolve()
    source_root = source_root.resolve()
    cases_root = dataset_root / "cases"
    manifest_path = dataset_root / "dataset_manifest.jsonl"
    review_queue_path = dataset_root / "annotation_review_queue.jsonl"
    cases_have_content = cases_root.exists() and any(cases_root.iterdir())
    existing = [path for path in (manifest_path, review_queue_path) if path.exists()]
    if cases_have_content:
        existing.insert(0, cases_root)
    if existing:
        raise FileExistsError(
            f"refusing to overwrite existing dataset output: {existing[0]}"
        )
    dataset_root.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix=".smoke-build-", dir=dataset_root) as temp:
        staging_root = Path(temp)
        staging_cases = staging_root / "cases"
        staging_cases.mkdir()
        manifests: list[dict[str, object]] = []
        review_records: list[dict[str, object]] = []
        for case_index, spec in enumerate(SMOKE_CASE_SPECS, start=1):
            manifest, review_record = build_one_case(
                spec=spec,
                case_index=case_index,
                source_root=source_root,
                cases_root=staging_cases,
            )
            manifests.append(manifest)
            review_records.append(review_record)

        staged_manifest = staging_root / "dataset_manifest.jsonl"
        staged_manifest.write_text(
            "\n".join(
                json.dumps(item, ensure_ascii=False, sort_keys=True)
                for item in manifests
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        staged_review_queue = staging_root / "annotation_review_queue.jsonl"
        staged_review_queue.write_text(
            "\n".join(
                json.dumps(item, ensure_ascii=False, sort_keys=True)
                for item in review_records
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        if cases_root.exists():
            cases_root.rmdir()
        staging_cases.replace(cases_root)
        staged_manifest.replace(manifest_path)
        staged_review_queue.replace(review_queue_path)

    return {
        "status": "passed",
        "case_count": len(SMOKE_CASE_SPECS),
        "manifest": str(manifest_path),
        "review_queue": str(review_queue_path),
        "data_version": DATA_VERSION,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, default=PROJECT_ROOT / "data")
    parser.add_argument(
        "--source-root",
        type=Path,
        default=(PROJECT_ROOT / "data/source_material/synthetic_image_pairs_v1"),
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        report = build_smoke_cases(args.dataset_root, args.source_root)
    except (OSError, ValueError) as exc:
        print(json.dumps({"status": "failed", "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
