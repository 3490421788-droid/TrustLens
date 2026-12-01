import type { Case, Evidence } from "../api/types";

export function commentHighlightIds(item: { localization: Pick<Evidence["localization"], "comment_ids" | "transform_chain"> }): string[] {
  const step = item.localization.transform_chain.find((entry) => entry.operation === "custom" && entry.name === "review_signal_presentation");
  if (!step || step.operation !== "custom" || step.parameters.scope !== "candidate_signals") return [];
  const ids = step.parameters.highlight_comment_ids;
  // 语义主题簇或审阅范围不是异常；只采用生产者明确提供的信号定位。
  return Array.isArray(ids) ? ids.filter((id): id is string => typeof id === "string" && item.localization.comment_ids.includes(id)) : [];
}

export function highlightedText(text: string, span: Evidence["localization"]["text_span"]): { before: string; selected: string; after: string } | null {
  const characters = Array.from(text);
  if (!span || !Number.isInteger(span.start) || !Number.isInteger(span.end) || span.start < 0 || span.end <= span.start || span.end > characters.length) return null;
  // 后端文本区间按 Unicode 字符计数，避免 emoji 使 JavaScript UTF-16 偏移失配。
  return { before: characters.slice(0, span.start).join(""), selected: characters.slice(span.start, span.end).join(""), after: characters.slice(span.end).join("") };
}

export function caseImageUrl(caseData: Case, image: Case["post"]["images"][number]): string | null {
  const parts = image.path.replaceAll("\\", "/").split("/");
  if (parts.some((part) => !part || part === "." || part === "..") || image.path.includes(":")) return null;
  if (caseData.case_id.startsWith("fixture_") && parts[0] === "fixtures") return `/${parts.map(encodeURIComponent).join("/")}`;
  return `/dataset/${encodeURIComponent(caseData.case_id)}/${parts.map(encodeURIComponent).join("/")}`;
}

export function evidenceTitle(item: Evidence): string {
  if (item.producer.role === "demo_fixture" || item.producer.method.startsWith("demo_fixture")) return "固定演示记录";
  const titles: Record<string, string> = { image_manipulation: "图片修改信号", image_generation: "图像生成信号", image_forensics: "图像核验", claim_verification: "功效宣称依据", review_forensics: "评论模式", cross_modal: "图文关系", content_parsing: "配图文字" };
  return titles[item.dimension] ?? "核验发现";
}
