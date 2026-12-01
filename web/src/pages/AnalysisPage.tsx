import { AlertTriangle, ArrowRight, Check, Clock3, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";

import { getRun } from "../api/client";
import { describeError } from "../api/errors";
import type { Run } from "../api/types";
import { runStatusLabels } from "../components/labels";
import { EmptyState, ErrorState, LoadingState } from "../components/PageState";
import { RunLedger } from "../components/RunLedger";
import { ModelFoundation } from "../components/ModelFoundation";
import { rememberReport } from "../data/reportHistory";

const terminalStatuses = new Set(["completed", "partial_failed", "failed"]);

export function AnalysisPage() {
  const { runId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const initialRun = (location.state as { run?: Run } | null)?.run ?? null;
  const [run, setRun] = useState<Run | null>(initialRun);
  const [loading, setLoading] = useState(!initialRun);
  const [error, setError] = useState<{ code?: string; message: string } | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    if (!runId) return;
    let disposed = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function refresh() {
      try {
        const current = await getRun(runId!);
        if (disposed) return;
        setRun(current);
        if (current.report_id && ["completed", "partial_failed"].includes(current.status)) rememberReport(current.run_id);
        setError(null);
        setLoading(false);
        if (!terminalStatuses.has(current.status)) {
          timer = setTimeout(refresh, 2000);
        }
      } catch (caught) {
        if (disposed) return;
        setError(describeError(caught));
        setLoading(false);
      }
    }

    void refresh();
    return () => {
      disposed = true;
      if (timer) clearTimeout(timer);
    };
  }, [runId, refreshKey]);

  if (!runId) return <EmptyState message="路由中缺少 Run ID。" />;
  if (loading) return <LoadingState label="正在读取分析状态" />;
  if (error) {
    return (
      <ErrorState
        code={error.code}
        message={error.message}
        onRetry={() => { setLoading(true); setRefreshKey((value) => value + 1); }}
      />
    );
  }
  if (!run) return <EmptyState message="该运行尚未产生状态快照。" />;

  const terminal = terminalStatuses.has(run.status);
  const reportReady = run.status === "completed" || run.status === "partial_failed";
  const degraded = run.modules.some(
    (module) => module.status === "fallback_completed" || module.fallback_used,
  );
  const runFailed = run.status === "failed";
  const resultLimited = degraded || run.status === "partial_failed";
  const moduleStatus = (names: string[]) => {
    if (run.runtime_profile === "local_fixture") return "固定演示／未运行模型";
    const selected = run.modules.filter((module) => names.includes(module.module_name));
    const notApplicable = selected.filter((module) => module.module_name === "mediapipe_face"
      && module.status === "skipped" && !module.fallback_used && !module.is_precomputed
      && module.retry_count === 0 && module.started_at === null
      && module.finished_at === null && module.duration_ms === null
      && module.output_evidence_ids.length === 0
      && ["FACE_PAIR_NOT_APPLICABLE", "FACE_PAIR_REQUIRED"].includes(module.failure_code ?? ""));
    const modules = selected.filter((module) => !notApplicable.includes(module));
    if (modules.some((module) => ["failed", "timed_out"].includes(module.status))) return "需要复核";
    if (modules.some((module) => module.status === "skipped")) return "未执行／上游不可用";
    if (modules.length > 0 && modules.every((module) => ["completed", "fallback_completed"].includes(module.status))) return notApplicable.length ? "已完成／单图人脸比较不适用" : "已完成";
    if (modules.some((module) => module.status === "running")) return "核验中";
    if (modules.length === 0 && notApplicable.length > 0) return "单图不适用／已跳过";
    if (terminal) return "未执行／本轮未启用";
    return "等待中";
  };
  const userChecks = [
    { title: "图片有没有明显修改或生成信号？", detail: "按材料检查局部异常和生成模型信号；单图不执行人脸前后比较。", modules: ["mediapipe_face", "iml_vit", "co_spy", "aide"] },
    { title: "功效宣称有没有可核验依据？", detail: "提取宣称，并在冻结知识库中寻找对应材料。", modules: ["claim_verification_rag"] },
    { title: "评论中有没有异常重复或集中？", detail: "比较语义主题、重复文字和本案例内的时间分布。", modules: ["review_forensics"] },
    { title: "图片与文字表达是否一致？", detail: "汇总上游证据，区分可支持与仍不可确定的关系。", modules: ["cross_modal"] },
  ];

  return (
    <div className="page-stack analysis-page">
      <div className="page-heading">
        <div>
          <h1>{runStatusLabels[run.status] ?? run.status}</h1>
          <p>{runFailed ? "这次核验未能完成。请查看失败原因后重试。" : terminal ? "各项核验已有执行记录，具体发现与建议在报告中查看。" : "正在把图片、宣称与评论放在一起核对。页面会自动更新真实执行状态。"}</p>
        </div>
        <span className={`status-tag ${runFailed ? "failed" : terminal && !resultLimited ? "success" : "active"}`}>
          {runFailed
            ? <X size={15} />
            : resultLimited
              ? <AlertTriangle size={15} />
              : terminal
                ? <Check size={15} />
                : <Clock3 size={15} />}
          {runStatusLabels[run.status] ?? run.status}
        </span>
      </div>

      <section className="analysis-overview" aria-labelledby="analysis-progress-title">
        <div className="analysis-overview-heading">
          <div><h2 id="analysis-progress-title">四个核验问题的执行状态</h2></div>
          {!terminal && <span className="polling-label"><Clock3 size={14} /> 每 2 秒自动刷新</span>}
        </div>
        <ol className="friendly-checks">
          {userChecks.map((item) => {
            const status = moduleStatus(item.modules);
            const unavailable = ["单图不适用／已跳过", "未执行／上游不可用", "未执行／本轮未启用", "固定演示／未运行模型"].includes(status);
            const done = status.startsWith("已完成");
            return (
              <li key={item.title} className={done ? "done" : status === "需要复核" ? "warning" : unavailable ? "unavailable" : "pending"}>
                <span className="friendly-check-icon">{done ? <Check size={16} /> : status === "需要复核" || unavailable ? <AlertTriangle size={16} /> : <Clock3 size={16} />}</span>
                <div><strong>{item.title}</strong><p>{item.detail}</p></div>
                <small>{status}</small>
              </li>
            );
          })}
        </ol>
      </section>

      <details className="technical-disclosure">
        <summary>查看完整运行与模块详情</summary>
        <RunLedger run={run} polling={!terminal} />
      </details>

      {run.status === "failed" && (
        <ErrorState code={run.failure_code ?? "RUN_FAILED"} message="本次运行失败，未生成可读取报告。" />
      )}
      {reportReady && (
        <div className={`next-action${resultLimited ? " degraded" : ""}`}>
          <div>
            <strong>{resultLimited ? "运行已降级完成" : "运行已完成"}</strong>
            <span>
              {resultLimited
                ? "部分模块使用安全降级结果；请在报告中核对证据限制后再作判断。"
                : "现在可以查看发现、对应证据与下一步建议。"}
            </span>
          </div>
          <button className="button primary" onClick={() => navigate(`/reports/${encodeURIComponent(run.run_id)}`)}>
            查看核验报告 <ArrowRight size={17} />
          </button>
        </div>
      )}
      <ModelFoundation />
    </div>
  );
}
