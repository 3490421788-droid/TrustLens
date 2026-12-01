import { ArrowDownRight, FileText, ImageIcon, MessageSquare, ScanSearch } from "lucide-react";
import { useEffect, useState } from "react";

import { getCase, replayArtifactUrl, runArtifactUrl } from "../api/client";
import type { Case, Evidence, Report } from "../api/types";
import { ImageComparison } from "./ImageComparison";
import { caseImageUrl, commentHighlightIds, evidenceTitle, highlightedText } from "./evidencePresentation";
import { caveatsForReader, findingForReader } from "./reportPresentation";

export function EvidenceExplorer({ report, evidence, replay, activeId, onSelect }: {
  report: Report; evidence: Evidence[]; replay: boolean; activeId: string | null; onSelect: (id: string) => void;
}) {
  const [source, setSource] = useState<Case | null>(null);
  const [sourceLoading, setSourceLoading] = useState(!replay);
  const [sourceFailed, setSourceFailed] = useState(false);
  const [manualTab, setManualTab] = useState<{ evidenceId: string | null; tab: "image" | "text" | "comment" } | null>(null);
  const active = evidence.find((item) => item.evidence_id === activeId) ?? evidence[0];
  const activeTab = manualTab?.evidenceId === (active?.evidence_id ?? null) ? manualTab.tab : active?.localization.target_type ?? "image";

  useEffect(() => {
    if (replay) return;
    let disposed = false;
    getCase(report.case_id).then((value) => {
      if (disposed) return;
      if (value.case_id !== report.case_id) { setSourceFailed(true); return; }
      setSource(value);
    }).catch(() => { if (!disposed) setSourceFailed(true); }).finally(() => { if (!disposed) setSourceLoading(false); });
    return () => { disposed = true; };
  }, [report.case_id, replay]);

  const images = source?.post.images.flatMap((item, index) => {
    const url = caseImageUrl(source, item);
    return url ? [{ id: item.image_id, url, label: source.post.images.length === 1 ? "提交的配图" : item.role === "before" ? "使用前配图" : item.role === "after" ? "使用后配图" : `配图 ${index + 1}` }] : [];
  }) ?? [];
  const commentIds = active ? commentHighlightIds(active) : [];
  const textParts = source && active?.localization.target_type === "text" ? highlightedText(source.post.content, active.localization.text_span) : null;
  const attachments = active?.provenance.artifacts.filter((item) => item.media_type.startsWith("image/")) ?? [];

  return (
    <section className="evidence-workspace" id="evidence-workspace" aria-labelledby="explorer-title">
      <div className="section-intro"><div><h2 id="explorer-title">把发现放回原内容</h2><p>选择右侧发现，查看它关联的材料与适用边界。</p></div><ScanSearch size={23} strokeWidth={1.4} aria-hidden="true" /></div>
      <div className="explorer-layout">
        <div className="source-pane">
          <div className="source-tabs" role="group" aria-label="原内容类型">{([
            { id: "image", label: "图片", icon: ImageIcon }, { id: "text", label: "正文", icon: FileText }, { id: "comment", label: "评论", icon: MessageSquare },
          ] as const).map(({ id, label, icon: Icon }) => <button type="button" key={id} aria-pressed={activeTab === id} onClick={() => setManualTab({ evidenceId: active?.evidence_id ?? null, tab: id })}><Icon size={15} />{label}</button>)}</div>

          {sourceLoading ? <p className="source-message" role="status">正在读取本次核验的输入材料…</p> : replay ? <div className="source-message"><ScanSearch size={30} strokeWidth={1.3} /><h3>这是一份历史证据快照</h3><p>冻结包未提供可绑定的原帖视图。这里展示包内证据附件，避免把当前素材当作历史输入。</p></div> : sourceFailed || !source ? <div className="source-message"><FileText size={30} strokeWidth={1.3} /><h3>原材料暂不可读取</h3><p>报告仍可阅读。当前无法取回对应案例，请通过技术详情核对证据引用。</p></div> : activeTab === "image" ? <ImageComparison key={source.case_id} images={images} selectedId={active?.localization.target_type === "image" ? active.localization.target_id : undefined} /> : activeTab === "text" ? <div className="source-text"><span>提交的正文</span><p>{textParts ? <>{textParts.before}<mark>{textParts.selected}</mark>{textParts.after}</> : source.post.content}</p><small>{textParts ? "高亮表示模型的审阅范围，不代表其中每一句都有异常。" : "当前发现没有可用的正文区间定位。"}</small></div> : <div className="source-comments">{source.comments.length === 0 ? <p className="source-message">本次没有评论输入，不能据此判断评论真实或虚假。</p> : source.comments.map((comment) => <article key={comment.comment_id} className={commentIds.includes(comment.comment_id) ? "highlighted-comment" : ""}><div><strong>评论 {source.comments.indexOf(comment) + 1}</strong>{commentIds.includes(comment.comment_id) && <span>重复信号待复核</span>}</div><p>{comment.text}</p><small>{comment.timestamp ? new Date(comment.timestamp).toLocaleString("zh-CN", { hour12: false }) : "未提供时间"}</small></article>)}{source.comments.length > 0 && <p className="comparison-note">相似主题不等于虚假评论。高亮仅表示生产者定位到的可观察信号。</p>}</div>}

          {active && attachments.length > 0 && <div className="evidence-attachments">{attachments.map((artifact) => <ArtifactPreview key={`${report.run_id}:${active.evidence_id}:${artifact.artifact_id}`} url={(replay ? replayArtifactUrl : runArtifactUrl)(report.run_id, active.evidence_id, artifact.artifact_id)} kind={artifact.kind} replay={replay} />)}</div>}
        </div>
        <div className="findings-pane"><h3>这次查到了什么 <span>{evidence.length}</span></h3>{evidence.length === 0 ? <p className="source-message">当前没有可读取证据。</p> : evidence.map((item) => <button type="button" className={`finding-choice${active?.evidence_id === item.evidence_id ? " selected" : ""}`} key={item.evidence_id} aria-pressed={active?.evidence_id === item.evidence_id} onClick={() => onSelect(item.evidence_id)}><span className="finding-choice-title"><strong>{evidenceTitle(item)}</strong><ArrowDownRight size={17} /></span><span>{findingForReader(item)}</span><small>查看对应的{item.localization.target_type === "comment" ? "评论" : item.localization.target_type === "text" ? "原文" : "图片"}</small></button>)}
          {active && <div className="finding-limitations"><strong>这条线索能说明什么</strong><ul>{caveatsForReader(active).map((item) => <li key={item}>{item}</li>)}</ul><a className="text-link" href={`#technical-${active.evidence_id}`} onClick={() => { const disclosure = document.getElementById("model-evidence-details"); if (disclosure instanceof HTMLDetailsElement) disclosure.open = true; }}>查看检测方法与原始记录<ArrowDownRight size={15} /></a></div>}
        </div>
      </div>
    </section>
  );
}

function ArtifactPreview({ url, kind, replay }: { url: string; kind: string; replay: boolean }) {
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");
  const [attempt, setAttempt] = useState(0);
  const title = kind === "mask" ? "待核查区域标记" : kind === "heatmap" ? "需要留意的区域" : "核验标记图";
  return <figure className="artifact-preview">
    {state === "loading" && <p role="status">正在读取证据附件…</p>}
    {state === "failed" ? <div className="source-message" role="status"><p>附件暂不可读取，可能已移除或未通过完整性校验。</p><button type="button" className="text-button" onClick={() => { setAttempt((value) => value + 1); setState("loading"); }}>重新读取附件</button></div> : <img key={attempt} src={`${url}${attempt ? `?retry=${attempt}` : ""}`} alt={title} onLoad={() => setState("ready")} onError={() => setState("failed")} />}
    <figcaption>{title} · {replay ? "来自历史报告" : "来自本次核验"}<br />标记用于辅助核对，不代表已证实这里经过修改。<br /><a className="text-link" href={url} target="_blank" rel="noreferrer">查看原始附件</a></figcaption>
  </figure>;
}
