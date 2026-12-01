import type { Report } from "../api/types";

export function buildEvidenceQuestions(report: Report): string[] {
  const questions = report.missing_information.map((item) => {
    if (item === "可判定的语义一致性模型结果") {
      return "请核对跨模态模型的输入和原始输出，确认哪些信息仍不可判定。";
    }
    if (item === "可用于人脸几何核验的单人脸前后图") {
      return "请提供来源可追溯、每张恰好一张人脸的前后图，以复核几何模块。";
    }
    return `请补充可核验的${item}。`;
  });
  if (report.conflicting_evidence_ids.length > 0) {
    questions.push(`请人工复核冲突证据：${report.conflicting_evidence_ids.join("、")}。`);
  }
  if (questions.length === 0) {
    questions.push("请复核 Evidence 定位与原始 Artifact，确认其适用边界。");
  }
  return questions;
}

export function buildRoleActions(report: Report): Array<{ role: string; actions: string[] }> {
  const missing = report.missing_information.length > 0
    ? `索取：${report.missing_information.join("、")}`
    : "核对原始材料与 Evidence 引用";
  return [
    {
      role: "消费者",
      actions: ["不要把风险指数当作造假概率或购买结论", missing],
    },
    {
      role: "平台审核员",
      actions: ["逐条打开支持/冲突 Evidence 与 Artifact", ...report.recommendations],
    },
    {
      role: "品牌与创作者",
      actions: ["保留原图、拍摄条件和功效材料的可追溯版本", missing],
    },
  ];
}
