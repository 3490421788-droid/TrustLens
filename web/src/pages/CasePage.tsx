import { ArrowLeft, ArrowRight, FileText, ImageIcon, MessageSquare, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { analyzeCase, createCase, getDatasetCase, getHealth } from "../api/client";
import { describeError } from "../api/errors";
import { ErrorState } from "../components/PageState";
import { ImageComparison } from "../components/ImageComparison";
import { ModelFoundation } from "../components/ModelFoundation";
import { caseImageUrl } from "../components/evidencePresentation";
import { buildFixtureCase, OFFLINE_PRESETS } from "../fixtures/case";

export function CasePage() {
  const navigate = useNavigate();
  const [fixture, setFixture] = useState(() => buildFixtureCase());
  const [runtimeProfile, setRuntimeProfile] = useState("checking");
  const [selectedPresetId, setSelectedPresetId] = useState(OFFLINE_PRESETS[0].caseId);
  const [loadingPreset, setLoadingPreset] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [healthRetry, setHealthRetry] = useState(0);
  const [error, setError] = useState<{ code?: string; message: string } | null>(null);
  const [errorAction, setErrorAction] = useState<"analysis" | "preset" | "health">("analysis");

  useEffect(() => {
    let disposed = false;
    getHealth().then(async (health) => {
      if (disposed) return;
      setRuntimeProfile(health.profile);
      if (health.profile === "local_fallback") {
        setLoadingPreset(true);
        try {
          const value = await getDatasetCase(OFFLINE_PRESETS[0].caseId);
          if (!disposed) setFixture(value);
        } catch (caught) {
          if (!disposed) { setErrorAction("preset"); setError(describeError(caught)); }
        } finally {
          if (!disposed) setLoadingPreset(false);
        }
      }
    }).catch(() => {
      if (!disposed) {
        setRuntimeProfile("unavailable");
        setErrorAction("health");
        setError({ message: "核验服务尚未连接。请启动项目服务后重新连接，当前仍可查看页面与模型说明。" });
      }
    });
    return () => { disposed = true; };
  }, [healthRetry]);

  async function selectPreset(caseId: string) {
    setSelectedPresetId(caseId);
    setLoadingPreset(true);
    setError(null);
    try { setFixture(await getDatasetCase(caseId)); }
    catch (caught) { setErrorAction("preset"); setError(describeError(caught)); }
    finally { setLoadingPreset(false); }
  }

  async function startAnalysis() {
    setSubmitting(true);
    setError(null);
    try {
      try { await createCase(fixture); }
      catch (caught) { if (describeError(caught).code !== "CASE_ALREADY_EXISTS") throw caught; }
      const run = await analyzeCase(fixture.case_id);
      sessionStorage.setItem("trustlens:lastCaseId", fixture.case_id);
      navigate(`/analysis/${encodeURIComponent(run.run_id)}`, { state: { run } });
    } catch (caught) { setErrorAction("analysis"); setError(describeError(caught)); }
    finally { setSubmitting(false); }
  }

  const real = runtimeProfile === "local_fallback";
  const ready = runtimeProfile === "local_fixture" || (real && fixture.case_id === selectedPresetId);
  const images = fixture.post.images.map((item, index) => ({
    id: item.image_id,
    url: caseImageUrl(fixture, item) ?? "",
    label: item.role === "before" ? "使用前配图" : item.role === "after" ? "使用后配图" : `配图 ${index + 1}`,
  }));
  const selectedPreset = OFFLINE_PRESETS.find((item) => item.caseId === selectedPresetId);
  const actionDisabled = !ready || submitting || loadingPreset;
  const actionContent = submitting || loadingPreset ? <><span className="button-spinner" />{submitting ? "正在提交核验" : "正在载入内容"}</> : <>开始核验<ArrowRight size={17} /></>;

  return (
    <div className="page-stack case-page">
      <Link className="text-link breadcrumb" to="/home"><ArrowLeft size={15} />返回品牌首页</Link>
      <header className="task-intro"><div><h1>从一条内容开始。</h1><p>查看美妆内容的配图、宣称与评论，<br />再把它们交给 Agent，一起核对依据。</p><div className="task-start"><button type="button" className="button primary" disabled={actionDisabled} onClick={startAnalysis}>{actionContent}</button><a className="text-link" href="#case-content">先查看材料<ArrowRight size={16} /></a></div></div><ModelFoundation /></header>

      <div className="notice mode-notice" role="status">
        <ShieldAlert size={19} aria-hidden="true" />
        <div><strong>{real ? "合成输入 · 本机实时核验" : runtimeProfile === "unavailable" ? "服务未连接 · 暂不能开始核验" : runtimeProfile === "checking" ? "正在连接核验服务" : "固定演示 · 不运行真实模型"}</strong>
          <span>{real ? "预置输入不代表已预跑结果。具体启用模型以本次报告为准，模型信号不直接证明功效或造假。" : "当前图片和正文为团队合成案例。固定演示仅用于接口与交互，不读取图片像素，也不代表模型判断。"}</span></div>
      </div>

      {error && <ErrorState code={error.code} message={error.message} onRetry={() => {
        if (errorAction === "preset") void selectPreset(selectedPresetId);
        else if (errorAction === "health") { setError(null); setRuntimeProfile("checking"); setHealthRetry((value) => value + 1); }
        else void startAnalysis();
      }} />}

      {real && <section className="preset-section" aria-labelledby="preset-title">
        <div className="section-intro"><div><h2 id="preset-title">离线预置案例</h2><p>从一条具体的美妆内容，理解核验能回答什么。</p></div><span className="subtle-label">四个场景 · 团队全合成</span></div>
        <div className="preset-grid">{OFFLINE_PRESETS.map((preset, index) => <button type="button" className={`preset-card${selectedPresetId === preset.caseId ? " selected" : ""}`} aria-pressed={selectedPresetId === preset.caseId} disabled={loadingPreset || submitting} onClick={() => void selectPreset(preset.caseId)} key={preset.caseId}>
          <span className="preset-art"><img src={`/dataset/${preset.caseId}/images/after.png`} alt="" loading="lazy" /><span><ArrowRight size={15} /></span></span>
          <strong>{preset.title}</strong><span>{preset.focus}</span><span className="sr-only">{preset.caseId}</span><small>案例 {index + 1}</small>
        </button>)}</div>
      </section>}

      <section className="case-content" id="case-content" aria-labelledby="content-title">
        <div className="section-intro"><div><h2 id="content-title">{real ? "你正在核验的内容" : "合成护肤效果样例"}</h2><p>{real ? selectedPreset?.title : "从配图到宣称，把需要核对的材料放在一起。"}</p></div><span className="status-tag neutral">团队合成</span></div>
        <div className="case-layout">
          <ImageComparison images={images} />
          <div className="case-details">
            <div className="claim-block"><span><FileText size={15} />这条内容的宣称</span><blockquote>{fixture.post.content}</blockquote></div>
            <div className="input-inventory"><span><ImageIcon size={16} />{fixture.post.images.length} 张配图</span><span><MessageSquare size={16} />{fixture.comments.length > 0 ? `${fixture.comments.length} 条评论` : "未提供评论"}</span></div>
            {fixture.comments.length > 0 && <div className="comment-preview"><p>“{fixture.comments[0].text}”</p><span>评论原文节选</span></div>}
            <div className="case-next"><button type="button" className="button primary" disabled={actionDisabled} onClick={startAnalysis}>{actionContent}</button><p>查看风险判断、具体证据和下一步建议。</p></div>
            <details className="technical-disclosure source-details"><summary>查看案例来源与编号</summary><dl className="definition-grid"><div><dt>案例 ID</dt><dd><code>{fixture.case_id}</code></dd></div><div><dt>数据来源</dt><dd>项目内部合成样本</dd></div><div><dt>素材身份</dt><dd>全合成，仅用于演示与工程核验</dd></div></dl></details>
          </div>
        </div>
      </section>

    </div>
  );
}
