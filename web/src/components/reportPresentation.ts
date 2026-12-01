import type { DimensionResult, Evidence, Report, Run } from "../api/types";

// 只解释已有结果，不补充模型没有给出的发现，也不改写原始报告。
export function findingForReader(item: Evidence): string {
  if (item.producer.method.startsWith("demo_fixture") || item.producer.role === "demo_fixture") return "这是一条固定演示记录，用于体验报告阅读，不代表对这份图片的实际判断。";
  if (item.producer.method === "mediapipe_alignment_v1") return "已对齐两张图中的人脸，并比较位置和轮廓变化。姿态、表情和裁切也会影响比较结果。";
  if (item.dimension !== "content_parsing" || !item.producer.method.startsWith("ppocr")) return item.finding;
  const count = item.finding.match(/提取\s*(\d+)\s*个文本框/);
  const uncertain = item.finding.match(/(\d+)\s*个低置信度文本/);
  if (!count) return "已读取配图中的文字。这只能帮助核对内容，不能证明宣传属实。";
  return `从图片中读到 ${count[1]} 段文字。${uncertain && Number(uncertain[1]) > 0 ? `其中 ${uncertain[1]} 段识别不确定，需要进一步核对。` : "识别出的文字仍需与原图对照。"}`;
}

export function caveatsForReader(item: Evidence): string[] {
  if (item.producer.role === "demo_fixture" || item.producer.method.startsWith("demo_fixture")) return ["固定演示不能用于判断你提交的内容是否真实。"];
  if (item.dimension === "content_parsing") return ["读到图片上的文字，不代表文字里的功效或承诺已经得到证实。"];
  if (item.dimension === "cross_modal") return ["这里核对的是图片与文字能否对应。", "画面与描述相符，也不能单独证明产品功效、拍摄经过或图片没有经过修改。"];
  if (item.producer.role === "geometry_alignment_baseline") return ["这里只比较前后图片的几何变化，不能单独确认修图或合成。"];
  if (item.dimension === "review_forensics") return ["评论相似是需要核查的线索，不能直接认定评论是假的。"];
  return ["请结合原图和来源记录理解这条线索；它不能单独替代对内容真实性的核查。"];
}

export function dimensionForReader(dimension: DimensionResult, evidence: Evidence[], run: Run | null) {
  const related = evidence.filter((item) => dimension.evidence_ids.includes(item.evidence_id));
  if (dimension.dimension === "claim_verification" && related.length > 0 && related.every((item) => item.dimension === "content_parsing")) {
    return { status: "还缺宣传依据", summary: related.map(findingForReader).join(" "), meaning: "目前只读取了配图文字，还不能确认其中的功效说法。需要有可靠出处的功效资料或原始记录。" };
  }
  if (dimension.status === "unavailable") {
    if (dimension.dimension === "image_forensics" && run?.modules.some((module) => module.status === "failed" && module.failure_code === "FACE_COUNT_UNSUPPORTED")) {
      return { status: "前后图片暂不能比较", summary: "每张图片都需要能清楚识别一张人脸；这次材料没有满足这一条件。", meaning: "请分别提供使用前和使用后各一张单人照片，避免拼图、多人合照或遮挡人脸。这里没有得出图片真假的结论。" };
    }
    if (dimension.dimension === "review_forensics" && /未提供评论|没有评论|未输入评论/.test(dimension.summary)) {
      return { status: "未提供评论", summary: "这次没有提交评论，因此没有核验评论是否存在可疑模式。", meaning: "需要核对评论时，可补充原帖中的评论内容。" };
    }
    if (dimension.dimension === "image_forensics" && run?.modules.some((module) => module.status === "skipped" && module.failure_code === "FACE_PAIR_NOT_APPLICABLE")) {
      return { status: "单图未做前后对比", summary: "这次只提交了一张图片，没有进行两张原图之间的人脸变化比较。", meaning: "这项检查没有得出图片真假的结论。需要比较前后变化时，可分别提供使用前和使用后的原图。" };
    }
    return { status: "本项暂未得出结果", summary: "这项核验没有得到可用的结果。", meaning: "不能根据这一项判断内容真实或没有问题；具体执行原因可在技术记录中查看。" };
  }
  if (dimension.dimension === "image_forensics" && related.length > 0 && related.every((item) => item.producer.method === "mediapipe_alignment_v1")) {
    return { status: "已比较前后人脸", summary: related.map(findingForReader).join(" "), meaning: "这项比较不能单独确认图片是否修过、两图是否为同一个人，或产品是否有效。" };
  }
  if (dimension.dimension === "cross_modal") {
    const conflict = related.some((item) => item.relation.status === "contradicts");
    const supports = related.some((item) => item.relation.status === "supports");
    return { status: conflict ? "有对不上的地方" : dimension.status === "completed" ? "已核对图文" : "仍需核实", summary: dimension.summary, meaning: conflict ? "请对照原图查看具体冲突，再核对帖子的说法。" : supports ? "图片与描述能够对应，不等于功效、使用天数或未经修图的说法已经被证实。" : "当前还不能确认图片是否支持原文的说法，没有明确冲突也不代表图文一致。" };
  }
  return { status: dimension.status === "completed" ? "已完成检查" : "仍需补充依据", summary: dimension.summary, meaning: "结合下面的对应证据阅读。这项结果需要放回原内容理解，不能单独保证内容真实。" };
}

export function meaningForReader(report: Report): { title: string; description: string } {
  switch (report.overall.verdict) {
    case "insufficient": return { title: "先核对依据，再作判断", description: "现有材料还不足以确认这条内容是否可信。看到外观变化，也不等于宣传中的功效已经得到证实。" };
    case "high_risk": return { title: "有需要优先核查的线索", description: "请先查看具体风险依据，再决定是否相信或转发。这份判断仍受当前材料和检查范围限制。" };
    case "medium_risk": return { title: "先留意这些可疑之处", description: "报告发现了需要继续核查的线索。结合原图、来源和具体证据，再作判断。" };
    case "low_risk": return { title: "仍要结合来源判断", description: "本次检出的风险线索较少，但检查范围有限，不能据此保证内容真实或宣传有效。" };
  }
}

export function nextStepForReader(text: string): string {
  const known: Record<string, string> = {
    "宣称来源证据": "支持功效说法的原始资料或可靠出处",
    "评论输入": "原帖评论（需要核验评论时再补充）",
    "可用于人脸几何核验的单人脸前后图": "分开保存的前后原图（需要比较前后变化时再补充）",
    "结合原始拍摄条件和可核验功效材料继续复核": "查看原始图片、拍摄记录和有可靠出处的功效资料，再判断是否相信这条宣传。",
  };
  return known[text] ?? text;
}
