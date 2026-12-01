import { AlertTriangle, Check, Clock3, Minus, RefreshCw, X } from "lucide-react";

import type { Run } from "../api/types";
import { runStatusLabels } from "./labels";
import { EmptyState } from "./PageState";

export function RunLedger({
  run,
  polling = false,
  title = "模块状态",
}: {
  run: Run;
  polling?: boolean;
  title?: string;
}) {
  return (
    <>
      <div className="run-summary">
        <div><span>Run ID</span><code>{run.run_id}</code></div>
        <div><span>Case ID</span><code>{run.case_id}</code></div>
        <div><span>运行档</span><strong>{run.runtime_profile}</strong></div>
        <div><span>耗时</span><strong>{run.duration_ms === null ? "进行中" : `${run.duration_ms} ms`}</strong></div>
      </div>

      <section className="work-section">
        <div className="section-heading">
          <div><h2>{title}</h2></div>
          {polling && <span className="polling-label"><RefreshCw className="spin" size={14} /> 自动轮询</span>}
        </div>
        {run.modules.length === 0 ? (
          <EmptyState message="该运行尚未登记模块。" />
        ) : (
          <div className="module-list">
            {run.modules.map((module) => {
              const failed = ["failed", "timed_out"].includes(module.status);
              const moduleDegraded = module.status === "fallback_completed" || module.fallback_used;
              const pending = ["queued", "running"].includes(module.status);
              const skipped = module.status === "skipped";
              const iconState = failed
                ? "failed"
                : moduleDegraded
                  ? "degraded"
                  : pending
                    ? "pending"
                    : skipped
                      ? "neutral"
                      : "done";
              return (
                <div className="module-row" key={module.module_name}>
                  <span className={`module-icon ${iconState}`}>
                    {failed
                      ? <X size={15} />
                      : moduleDegraded
                        ? <AlertTriangle size={15} />
                        : pending
                          ? <Clock3 className={module.status === "running" ? "spin" : undefined} size={15} />
                          : skipped
                            ? <Minus size={15} />
                            : <Check size={15} />}
                  </span>
                  <div className="module-details">
                    <strong>{module.module_name}</strong>
                    <span>{module.model_profile}</span>
                    <span className="module-run-facts">
                      开始：<time dateTime={module.started_at ?? undefined}>{module.started_at ?? "-"}</time>
                      {" · "}结束：<time dateTime={module.finished_at ?? undefined}>{module.finished_at ?? "-"}</time>
                      {" · "}重试：{module.retry_count}
                      {" · "}Fallback：{module.fallback_used ? "是" : "否"}
                    </span>
                    <span className="module-evidence-ids">
                      Evidence：{module.output_evidence_ids.length > 0
                        ? module.output_evidence_ids.map((evidenceId) => <code key={evidenceId}>{evidenceId}</code>)
                        : "-"}
                    </span>
                    {module.failure_code && (
                      <span className="module-run-facts">原因：<code>{module.failure_code}</code></span>
                    )}
                  </div>
                  <span className="module-status">{runStatusLabels[module.status] ?? module.status}</span>
                  <span className="module-duration">{module.duration_ms === null ? "-" : `${module.duration_ms} ms`}</span>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </>
  );
}
