import { ArrowDownRight } from "lucide-react";
import type { Evidence } from "../api/types";
import { focusLabels, getSubmission } from "../data/submission";
import "../submission.css";

export function SubmissionReadingNote({ runId, caseId, evidence, onSelect }: { runId: string; caseId: string; evidence: Evidence[]; onSelect: (id: string) => void }) {
  const context = getSubmission(runId, caseId);
  if (!context) return null;
  const dimensions = context.focus === "image" ? ["image_forensics", "image_generation", "image_manipulation"] : context.focus === "claim" ? ["claim_verification"] : context.focus === "comment" ? ["review_forensics"] : [];
  const related = dimensions.length ? evidence.find((item) => dimensions.includes(item.dimension)) : evidence[0];
  return <section className="submission-reading-note" aria-labelledby="submission-reading-title"><h2 id="submission-reading-title">你的阅读关注：{focusLabels[context.focus]}</h2>{context.note && <p>{context.note}</p>}<small>这是你提交时的关注说明，与报告判断分开，仅保存在本次浏览器会话中。</small>{related ? <a className="text-link" href="#evidence-workspace" onClick={() => onSelect(related.evidence_id)}>查看相关证据<ArrowDownRight size={15} /></a> : <p>本次没有产生该方向的可读取证据，请查看模块状态与报告局限。</p>}</section>;
}
