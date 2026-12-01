import type { Case } from "../api/types";

export interface OfflinePreset {
  caseId: string;
  title: string;
  focus: string;
}

export const OFFLINE_PRESETS: readonly OfflinePreset[] = [
  { caseId: "case_smoke_001", title: "痘痘消除与磨皮", focus: "局部移除 / 皮肤平滑" },
  { caseId: "case_smoke_004", title: "光照与曝光误导", focus: "拍摄条件 / 可比性" },
  { caseId: "case_smoke_012", title: "虚构临床语境", focus: "场景替换 / 专业背书" },
  { caseId: "case_smoke_011", title: "下颌几何变形", focus: "人脸几何 / 图文一致性" },
] as const;

export function makeFixtureId(): string {
  const time = Date.now().toString(36);
  const random = crypto.randomUUID().replaceAll("-", "").slice(0, 8);
  return `${time}_${random}`;
}

export function buildFixtureCase(suffix = makeFixtureId()): Case {
  return {
    schema_version: "1.0",
    case_id: `fixture_${suffix}`,
    source_type: "dataset_folder",
    post: {
      content: "连续使用7天，细纹全部消失，肌肤状态显著改善。",
      images: [
        {
          image_id: "img_01",
          path: "fixtures/baseline.png",
          role: "before",
          sha256: "0914cdd118ae67816d0ba501913368618a046b5351508be14cf97adb1418d6c3",
        },
        {
          image_id: "img_02",
          path: "fixtures/manipulated.png",
          role: "after",
          sha256: "ff11b9ae7a2f368fbcf27fd8e1d529a689a32e167bf66506dbd8266e5884ee8b",
        },
      ],
    },
    comments: [],
    metadata: {
      platform: "synthetic",
      product_name: "合成护肤效果样例",
      ingested_at: new Date().toISOString(),
    },
  };
}

export function buildRealCase(): Case {
  return {
    schema_version: "1.0",
    case_id: "case_smoke_011",
    source_type: "team_synthetic_pair",
    post: {
      content: "【全合成测试帖·下颌几何变形】帖子宣称：产品使用后下颌轮廓自然收窄并形成V脸。配图为虚构对象的before/after素材，仅用于TrustLens内部联调，不代表真实产品功效。",
      images: [
        {
          image_id: "img_before",
          path: "images/before.png",
          role: "before",
          sha256: "8a377845ebd29f5dffa05414a5a3b0c5630cd0b8e9c0238e61468cc1b7454b55",
        },
        {
          image_id: "img_after",
          path: "images/after.png",
          role: "after",
          sha256: "9ca8add1b0eea3431f5b06339e36e641f3ac4e37dee7bdc00cde6317665db600",
        },
      ],
    },
    comments: [
      {
        comment_id: "c001",
        account_id_hash: "sha256:6f5df26cf8dc94756ca6e0bb17c6fa2817d7ccbec3b524124b35f1050095a159",
        text: "看起来变化很明显，请问是否有原始拍摄条件和检测报告？",
        rating: 4,
        timestamp: "2026-08-12T10:05:00+08:00",
      },
      {
        comment_id: "c002",
        account_id_hash: "sha256:89a19732c0c6393d2f6f01032b7953d3366394de17241a9e731f4102870015e9",
        text: "效果太好了，已经准备下单。",
        rating: 5,
        timestamp: "2026-08-12T10:08:00+08:00",
      },
    ],
    metadata: {
      platform: "synthetic",
      product_name: null,
      ingested_at: "2026-08-06T10:00:00+08:00",
    },
  };
}
