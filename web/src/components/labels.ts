export const runStatusLabels: Record<string, string> = {
  queued: "等待中",
  running: "运行中",
  validating: "校验输入",
  parsing: "解析内容",
  analyzing: "执行分析",
  fusing: "融合证据",
  reporting: "生成报告",
  completed: "已完成",
  fallback_completed: "降级完成",
  partial_failed: "部分完成",
  skipped: "已跳过",
  timed_out: "超时",
  failed: "失败",
};

export const dimensionLabels: Record<string, string> = {
  claim_verification: "宣传里的说法有依据吗？",
  image_forensics: "图片有没有可疑之处？",
  review_forensics: "评论有没有可疑迹象？",
  cross_modal: "图片和文字对得上吗？",
};

export const dimensionStatusLabels: Record<string, string> = {
  completed: "已完成",
  insufficient: "证据不足",
  unavailable: "当前不可用",
};

export const verdictLabels: Record<string, string> = {
  low_risk: "低风险",
  medium_risk: "中风险",
  high_risk: "高风险",
  insufficient: "证据不足",
};

export const evidenceStrengthLabels: Record<string, string> = {
  low: "有限",
  medium: "较充分",
  high: "充分",
};

export const inputQualityLabels: Record<string, string> = {
  acceptable: "可以使用",
  degraded: "有内容需复核",
  unusable: "材料无法使用",
};
