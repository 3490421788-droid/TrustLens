"""Prepare v3 development-only claim-type drafts, never blind-test labels."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

LABELS = ("efficacy", "absolute", "time_bound", "medical", "endorsement")
DATASET_VERSION = "claim_type_development_pipeline_smoke_2026-09-15_v3"
ALLOWED_USES = (
    "internal_supervised_training_pipeline_smoke_after_independent_approval",
    "competition_testing_non_metric_with_synthetic_disclosure",
    "competition_demo_video_ppt_live_with_synthetic_disclosure",
)
FAMILIES = (
    (
        "涂抹后让肌肤保持水润。",
        "任何肤质都绝不会过敏。",
        "使用七天就能看到变化。",
        "这款产品可以治疗皮炎。",
        "皮肤科专家推荐这款产品。",
        "这只瓶子的容量为三十毫升。",
    ),
    (
        "这款乳液帮助减少干燥感。",
        "每个人使用后一定有效。",
        "三日内即可见效。",
        "可以用它代替湿疹药物。",
        "某研究院为这款乳液背书。",
        "包装上的盖子是蓝色的。",
    ),
    (
        "面霜有助于改善细纹外观。",
        "所有消费者都会满意。",
        "两周之后就能看到结果。",
        "它能够治好痤疮。",
        "该面霜得到专业协会推荐。",
        "外盒内附有一把小勺。",
    ),
    (
        "洁面产品能洗去表面油污。",
        "无论怎样使用都不会失败。",
        "一夜之间就会显出效果。",
        "它是皮肤疾病的治疗方案。",
        "我们请来医生为洁面产品作推荐。",
        "泵头每次按压会出液。",
    ),
    (
        "精华有助于淡化色斑外观。",
        "保证对所有人百分之百有效。",
        "连续用十天即可观察到改善。",
        "使用精华可以替代处方治疗。",
        "医院团队为精华提供了背书。",
        "标签印在瓶身背面。",
    ),
    (
        "护手霜可以缓解手部干燥感。",
        "不存在任何不适用的人群。",
        "四十八小时内就能产生效果。",
        "这支产品用于医治接触性皮炎。",
        "护手霜由知名专家联名推荐。",
        "管口有一层铝箔封膜。",
    ),
    (
        "这款唇部护理产品帮助保湿。",
        "无一例外都能达到预期。",
        "五天之内能够看到变化。",
        "它能治疗唇炎。",
        "牙科医师公开推荐这款护理品。",
        "旋开盖子可以看到膏体。",
    ),
    (
        "面膜可以减少紧绷感。",
        "产品不会对任何人产生副作用。",
        "敷一次马上就能显出效果。",
        "面膜是治疗敏感性皮肤疾病的药物。",
        "临床专家为面膜代言推荐。",
        "每袋内有一片折叠膜布。",
    ),
    (
        "身体乳能帮助皮肤维持柔软。",
        "不可能出现任何无效的情况。",
        "二十四小时即可获得效果。",
        "用身体乳就能治愈皮肤感染。",
        "权威医学机构推荐使用此乳液。",
        "这款包装采用圆形瓶底。",
    ),
    (
        "眼周护理霜有助于改善干燥外观。",
        "承诺人人都能得到完全一致的结果。",
        "九天以后即可出现可见效果。",
        "它可以作为眼周皮肤疾病的治疗用药。",
        "眼科专家为护理霜提供推荐。",
        "盒内说明书折成了四页。",
    ),
)


def rows() -> list[dict[str, object]]:
    result: list[dict[str, object]] = []
    for group, texts in enumerate(FAMILIES, 1):
        for index, text in enumerate(texts):
            proposed = [] if index == 5 else [LABELS[index]]
            if group in {1, 4, 5, 7, 8, 9, 10} and index == 4:
                proposed = ["medical", "endorsement"]
            result.append(
                {
                    "sample_id": f"claim_type_draft_{group:02d}_{index + 1:02d}",
                    "group_id": f"authored_recipe_{group:02d}",
                    "text": text,
                    "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    "target": {"start": 0, "end": len(text)},
                    "proposed_labels": proposed,
                    "approved_labels": None,
                    "review_status": "draft",
                    "created_by_role": "member_b_assisted_draft",
                    "reviewed_by_role": None,
                    "approved_at": None,
                    "dataset_version": DATASET_VERSION,
                    "dataset_role": "development_pipeline_smoke",
                    "development_partition": "development",
                    "split_proposal": None,
                    "split_frozen": False,
                    "template_family_id": "shared_six_slot_claim_recipe_v1",
                    "source": {
                        "source_type": "team_created_ai_assisted_synthetic_text",
                        "generation_tool": "OpenAI Codex desktop agent",
                        "exact_model_id": None,
                        "exact_model_id_status": "not_exposed_to_execution_session",
                        "recipe_version": "shared_six_slot_claim_recipe_v1",
                        "external_text_copied": False,
                        "human_responsibility": "member_b_accepts_authorship_and_must_not_self_review_labels",
                    },
                    "license_or_permission": {
                        "status": "project_owner_authorized_pending_independent_scope_review",
                        "basis": "project_owner_explicitly_confirmed_permission_for_all_project_data",
                        "allowed_uses": ALLOWED_USES,
                        "public_redistribution": False,
                        "synthetic_disclosure_required": True,
                    },
                    "training_authorized": False,
                    "factual_truth_label": None,
                }
            )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.output.resolve().is_relative_to(root):
        parser.error("annotation drafts must remain outside Git")
    payload = "".join(
        json.dumps(row, ensure_ascii=False) + "\n" for row in rows()
    ).encode("utf-8")
    with args.output.open("xb") as stream:
        stream.write(payload)
    print(
        json.dumps(
            {
                "draft_count": 60,
                "template_family_count": 1,
                "dataset_role": "development_pipeline_smoke",
                "canonical_time_label": "time_bound",
                "size_bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
                "training_authorized": False,
            }
        )
    )


if __name__ == "__main__":
    main()
