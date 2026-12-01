import { AlertTriangle, ArrowLeft, ArrowRight, Database, ScanSearch } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { getEvidence, getReplay, getReport, getRun, replayArtifactUrl, runArtifactUrl } from "../api/client";
import { describeError } from "../api/errors";
import type { Evidence, Report, Run } from "../api/types";
import {
  dimensionLabels,
  evidenceStrengthLabels,
  inputQualityLabels,
} from "../components/labels";
import { EmptyState, ErrorState, LoadingState } from "../components/PageState";
import { buildEvidenceQuestions, buildRoleActions } from "../components/reportActions";
import { RunLedger } from "../components/RunLedger";
import { EvidenceExplorer } from "../components/EvidenceExplorer";
import { methodLabels } from "../components/modelCatalog";
import { commentHighlightIds, evidenceTitle } from "../components/evidencePresentation";
import { dimensionForReader, nextStepForReader } from "../components/reportPresentation";
import { ReportCover } from "../components/ReportCover";
import { SubmissionReadingNote } from "../components/SubmissionReadingNote";
import { rememberReport } from "../data/reportHistory";

const relationLabels: Record<string, string> = {
  supports: "支持风险信号",
  contradicts: "反驳风险信号",
  insufficient: "证据不足",
  unknown: "关系未定",
};

type ReviewPresentation = {
  scope: string;
  highlight_comment_ids: string[];
  reasons: Array<{ code: string; comment_ids: string[] }>;
};

function reviewPresentation(item: Evidence): ReviewPresentation | null {
  const step = item.localization.transform_chain.find((candidate) =>
    candidate.operation === "custom" && candidate.name === "review_signal_presentation"
  );
  if (!step || step.operation !== "custom") return null;
  const value = step.parameters;
  if (
    typeof value.scope !== "string"
    || !Array.isArray(value.highlight_comment_ids)
    || !value.highlight_comment_ids.every((entry) => typeof entry === "string")
    || !Array.isArray(value.reasons)
  ) return null;
  const reasons = value.reasons.filter((entry): entry is { code: string; comment_ids: string[] } => {
    if (!entry || typeof entry !== "object") return false;
    const record = entry as Record<string, unknown>;
    return typeof record.code === "string"
      && Array.isArray(record.comment_ids)
      && record.comment_ids.every((id) => typeof id === "string");
  });
  return { scope: value.scope, highlight_comment_ids: commentHighlightIds(item), reasons };
}

function ListBlock({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="list-block">
      <h3>{title}</h3>
      {items.length === 0 ? <span className="muted">无</span> : (
        <ul>{items.map((item) => <li key={item}>{item}</li>)}</ul>
      )}
    </div>
  );
}

export function ReportPage({ replay = false }: { replay?: boolean }) {
  const { runId } = useParams();
  const navigate = useNavigate();
  const [report, setReport] = useState<Report | null>(null);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [replayRun, setReplayRun] = useState<Run | null>(null);
  const [liveRun, setLiveRun] = useState<Run | null>(null);
  const [loading, setLoading] = useState(Boolean(runId));
  const [error, setError] = useState<{ code?: string; message: string } | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [activeEvidenceId, setActiveEvidenceId] = useState<string | null>(null);

  useEffect(() => {
    if (!runId) return;
    let disposed = false;
    const request = replay
      ? getReplay(runId).then((value) => [value.report, value.evidence, value.run] as const)
      : Promise.all([getReport(runId), getEvidence(runId)]).then(
          ([reportValue, evidenceValue]) => [reportValue, evidenceValue, null] as const,
        );
    if (!replay) getRun(runId).then((value) => { if (!disposed && value.run_id === runId) setLiveRun(value); }).catch(() => { /* 时间元数据不可用不阻断原报告读取。 */ });
    request
      .then(([reportValue, evidenceValue, runValue]) => { if (!disposed) { setReport(reportValue); setEvidence(evidenceValue); setReplayRun(runValue); setError(null); if (!replay) rememberReport(reportValue.run_id); } })
      .catch((caught: unknown) => { if (!disposed) setError(describeError(caught)); })
      .finally(() => { if (!disposed) setLoading(false); });
    return () => { disposed = true; };
  }, [runId, refreshKey, replay]);

  if (loading || (!error && report?.run_id !== runId)) return <LoadingState label="正在读取核验报告" />;
  if (error) return <ErrorState code={error.code} message={error.message} onRetry={() => { setLoading(true); setRefreshKey((v) => v + 1); }} />;
  if (!report) return <EmptyState message="该运行尚未生成报告。" />;

  const isFixture = report.overall.fusion_version.startsWith("demo_fixture");
  const evidenceQuestions = buildEvidenceQuestions(report);
  const roleActions = buildRoleActions(report);
  const currentRun = replayRun ?? liveRun;
  const dimensionViews = report.dimensions.map((dimension) => ({ dimension, ...dimensionForReader(dimension, evidence, currentRun) }));
  return (
    <div className="page-stack report-page">
      <button className="text-button" type="button" onClick={() => navigate(replay ? "/replays" : `/analysis/${encodeURIComponent(report.run_id)}`)}>
        <ArrowLeft size={16} /> {replay ? "返回预跑历史" : "返回分析状态"}
      </button>
      {replay && (
        <div className="replay-ribbon" role="status">
          <strong>预跑真实快照，不是现场推理</strong>
          <span>你正在查看之前完成的模型结果。本页读取冻结证据，不会重新运行模型。</span>
        </div>
      )}
      <ReportCover report={report} run={currentRun} replay={replay} />
      {!replay && <SubmissionReadingNote runId={report.run_id} caseId={report.case_id} evidence={evidence} onSelect={setActiveEvidenceId} />}
      <nav className="report-reading-nav" aria-label="报告阅读导航"><a href="#report-conclusion">核心结论</a><a href="#evidence-workspace">原图与证据</a><a href="#dimension-results">详细核验</a><a href="#next-steps-title">下一步建议</a></nav>

      <div className={`notice ${isFixture ? "danger-notice" : "warning-notice"}`}>
        <AlertTriangle size={19} />
        <div>
          <strong>{isFixture ? "固定演示结果，不代表真实模型判断" : "先看依据，保留判断"}</strong>
          <span>{isFixture ? "这份报告用于体验流程，不是“造假概率”，也没有实际检查预览图片。" : "核验结果提供可查证的线索；没有发现异常或暂时缺少证据，都不能保证内容真实。"}</span>
        </div>
      </div>

      <section className="key-findings" aria-labelledby="key-findings-title">
        <div className="section-heading"><div><h2 id="key-findings-title">这份报告最重要的发现</h2></div></div>
        <div className="key-finding-list">
          {dimensionViews.filter(({ dimension }) => dimension.evidence_ids.length > 0).sort((a, b) => Number(b.dimension.dimension === "cross_modal") - Number(a.dimension.dimension === "cross_modal")).slice(0, 3).map((view) => (
            <article key={view.dimension.dimension}>
              <div><strong>{dimensionLabels[view.dimension.dimension]}</strong><p>{view.summary}</p><p className="finding-meaning">{view.meaning}</p></div>
              <em>{view.status}</em>
            </article>
          ))}
        </div>
      </section>

      <EvidenceExplorer key={report.run_id} report={report} evidence={evidence} replay={replay} activeId={activeEvidenceId} onSelect={setActiveEvidenceId} />

      <section className="work-section report-dimensions" id="dimension-results">
        <div className="section-heading"><div><h2>这次分别核对了什么？</h2></div></div>
        <div className="dimension-grid">
          {dimensionViews.map(({ dimension, ...view }) => (
            <details className="dimension-item" key={dimension.dimension}>
              <summary className="dimension-title">
                <h3>{dimensionLabels[dimension.dimension]}</h3>
                <span className={`status-tag ${dimension.status === "completed" ? "success" : "neutral"}`}>
                  {view.status}
                </span>
                <span className="dimension-expand">展开依据</span>
              </summary>
              <p>{view.summary}</p>
              <p className="dimension-meaning">{view.meaning}</p>
              {dimension.evidence_ids.length > 0 && (
                <div className="evidence-ids">
                  <span>{dimension.evidence_ids.map((id) => (
                    <a className="text-link" href="#evidence-workspace" key={id} onClick={() => setActiveEvidenceId(id)}>查看{evidence.find((item) => item.evidence_id === id) ? evidenceTitle(evidence.find((item) => item.evidence_id === id)!) : "对应证据"}<ArrowRight size={14} /></a>
                  ))}</span>
                </div>
              )}
            </details>
          ))}
        </div>
      </section>

      <section className="report-next-steps" aria-labelledby="next-steps-title"><div><h2 id="next-steps-title">接下来，怎么做？</h2><p>这些材料能帮助你继续核实。</p></div><div><ListBlock title="建议先做" items={report.recommendations.map(nextStepForReader)} /><ListBlock title="可以补充的材料" items={report.missing_information.map(nextStepForReader)} /></div></section>

      <details className="technical-disclosure report-methods-disclosure"><summary>查看本次核验的范围与方法</summary>
        <div className="report-meta">
          <div><span>证据充分度</span><strong>{evidenceStrengthLabels[report.overall.evidence_sufficiency]}</strong></div>
          <div><span>输入质量</span><strong>{inputQualityLabels[report.overall.input_quality]}</strong></div>
          <div><span>可追溯证据</span><strong>{evidence.length} 条</strong></div>
          <div><span>报告耗时</span><strong>{(report.duration_ms / 1000).toLocaleString("zh-CN", { maximumFractionDigits: 2 })} 秒</strong></div>
        </div>
        <section className="report-models" aria-labelledby="report-models-title"><div><h2 id="report-models-title">这次使用的检测方法</h2><p>{isFixture ? "本次是固定接口演示，未执行真实模型。" : "名称来自本次证据记录，完整执行状态保留在下方。"}</p></div><div className="producer-list">{[...new Set(evidence.map((item) => item.producer.model_name))].map((name) => <span key={name}>{name}</span>)}{evidence.length === 0 && <span>当前没有模型证据记录</span>}</div><a className="text-link" href="/method">了解开源模型与职责</a></section>
        {currentRun && <RunLedger run={currentRun} title="完整执行记录" />}
      </details>

      <details className="technical-disclosure evidence-disclosure" id="model-evidence-details">
        <summary><ScanSearch size={17} /> 查看检测方法与原始记录</summary>
        <section className="work-section">
        <div className="section-heading"><div><ScanSearch size={19} /><h2>模型 Evidence 与 Artifact</h2></div></div>
        {evidence.length === 0 ? <EmptyState message="该运行没有可读取 Evidence。" /> : (
          <div className="evidence-detail-list">
            {evidence.map((item, index) => {
              const presentation = reviewPresentation(item);
              const scoreLabel = item.score.calibrated_score === null ? "未校准排序分" : "校准风险分";
              return (
              <article className="evidence-detail" id={`technical-${item.evidence_id}`} key={item.evidence_id}>
                <div className="evidence-detail-heading">
                  <span className="evidence-order">E{String(index + 1).padStart(2, "0")}</span>
                  <div>
                    <span className="evidence-method">{methodLabels[item.producer.method] ?? item.producer.role}</span>
                    <strong>{item.producer.model_name}</strong>
                    <code>{item.evidence_id}</code>
                  </div>
                  <div className="evidence-score-stack">
                    <small>{scoreLabel}</small>
                    <span className="status-tag neutral">{Math.round(item.score.risk_score * 100)} / 100</span>
                  </div>
                </div>
                <p>{item.finding}</p>
                <dl className="evidence-facts">
                  <div><dt>检测方法</dt><dd><code>{item.producer.method}</code></dd></div>
                  <div><dt>模型版本</dt><dd><code>{item.producer.model_revision}</code></dd></div>
                  <div><dt>证据强度</dt><dd>{evidenceStrengthLabels[item.score.evidence_strength]}</dd></div>
                  <div><dt>目标</dt><dd><code>{item.localization.target_id}</code></dd></div>
                  <div><dt>关系结论</dt><dd>{item.dimension === "cross_modal" && item.relation.status === "supports" ? "支持图文一致" : item.dimension === "cross_modal" && item.relation.status === "contradicts" ? "图文存在冲突" : relationLabels[item.relation.status] ?? item.relation.status}</dd></div>
                  <div><dt>阈值版本</dt><dd><code>{item.score.threshold_version}</code></dd></div>
                </dl>
                {presentation && (
                  <div className={`review-scope ${presentation.highlight_comment_ids.length > 0 ? "has-signals" : "scope-only"}`}>
                    <strong>{presentation.highlight_comment_ids.length > 0 ? "评论待核查定位" : "仅展示审阅范围"}</strong>
                    <span>{presentation.highlight_comment_ids.length > 0 ? `${presentation.highlight_comment_ids.length} 条评论命中可观察重复信号` : "没有可高亮的重复评论；语义主题簇不等同于异常评论。"}</span>
                    {presentation.highlight_comment_ids.length > 0 && <div>{presentation.highlight_comment_ids.map((id) => <code key={id}>{id}</code>)}</div>}
                    {presentation.reasons.map((reason) => <small key={`${reason.code}-${reason.comment_ids.join("-")}`}>{reason.code} · {reason.comment_ids.join(", ")}</small>)}
                  </div>
                )}
                <div className="artifact-list">
                  {item.provenance.artifacts.map((artifact) => (
                    <div className="artifact-row" key={artifact.artifact_id}>
                      <span>{artifact.kind}</span>
                      <a href={(replay ? replayArtifactUrl : runArtifactUrl)(report.run_id, item.evidence_id, artifact.artifact_id)} target="_blank" rel="noreferrer">
                        <code>{artifact.path}</code>
                      </a>
                      <code title="SHA-256">{artifact.sha256}</code>
                    </div>
                  ))}
                </div>
                <ul className="compact-list">{item.limitations.map((limitation) => <li key={limitation}>{limitation}</li>)}</ul>
              </article>
              );
            })}
          </div>
        )}
        </section>
      </details>

      <details className="technical-disclosure">
        <summary>查看完整报告引用与局限</summary>
        <section className="work-section">
        <div className="section-heading"><div><Database size={19} /><h2>证据引用与行动信息</h2></div></div>
        <div className="evidence-summary">
          <ListBlock title="支持证据 ID" items={report.supporting_evidence_ids} />
          <ListBlock title="冲突证据 ID" items={report.conflicting_evidence_ids} />
          <ListBlock title="缺失信息" items={report.missing_information} />
          <ListBlock title="建议" items={report.recommendations} />
          <ListBlock title="局限" items={report.limitations} />
          <ListBlock title="融合版本" items={[report.overall.fusion_version]} />
          <ListBlock title="内部风险指数（不是造假概率）" items={[String(report.overall.risk_score)]} />
        </div>
        <details className="raw-report-disclosure"><summary>查看报告原始字段</summary><pre>{JSON.stringify(report, null, 2)}</pre></details>
      </section>
      </details>

      <details className="technical-disclosure role-actions-disclosure"><summary>证据追问与角色行动</summary><section className="work-section">
        <div className="section-heading"><div><h2>证据追问与角色行动</h2></div></div>
        <div className="decision-actions">
          <ListBlock title="建议追问" items={evidenceQuestions} />
          <div className="role-action-grid">
            {roleActions.map((item) => (
              <article key={item.role}>
                <h3>{item.role}</h3>
                <ul>{item.actions.map((action) => <li key={action}>{action}</li>)}</ul>
              </article>
            ))}
          </div>
        </div>
      </section></details>
      <section className="report-closing"><div><h2>带着依据，做下一次选择。</h2><p>可以回到原材料继续查看，或重新开始一次核验。</p></div><div><Link className="button primary" to="/analyze">重新核验<ArrowRight size={17} /></Link><Link className="text-link" to="/home">返回首页<ArrowRight size={17} /></Link></div></section>
    </div>
  );
}
