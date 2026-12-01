import { ArchiveRestore, ArrowRight, Fingerprint, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { getReplays } from "../api/client";
import { describeError } from "../api/errors";
import type { ReplaySummary } from "../api/types";
import { EmptyState, ErrorState, LoadingState } from "../components/PageState";
import { OFFLINE_PRESETS } from "../fixtures/case";

export function ReplayPage() {
  const navigate = useNavigate();
  const [items, setItems] = useState<ReplaySummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<{ code?: string; message: string } | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let disposed = false;
    getReplays()
      .then((value) => {
        if (!disposed) {
          setItems(value.items);
          setError(null);
        }
      })
      .catch((caught: unknown) => {
        if (!disposed) setError(describeError(caught));
      })
      .finally(() => {
        if (!disposed) setLoading(false);
      });
    return () => { disposed = true; };
  }, [refreshKey]);

  if (loading) return <LoadingState label="正在核验预跑快照" />;
  if (error) return <ErrorState code={error.code} message={error.message} onRetry={() => { setLoading(true); setRefreshKey((value) => value + 1); }} />;

  return (
    <div className="page-stack archive-page">
      <div className="page-heading replay-heading">
        <div>
          <h1>预跑历史</h1>
          <p>回看之前完成的核验，继续追溯发现与证据。这里展示已校验的历史模型结果。</p>
        </div>
        <span className="contract-badge"><ShieldCheck size={15} /> 已校验的冻结记录</span>
      </div>

      <div className="notice replay-notice" role="status">
        <ArchiveRestore size={20} />
        <div>
          <strong>预跑真实快照，不是现场推理</strong>
          <span>历史结果与现场核验分开展示。读取时核对冻结包，打开报告不会触发模型。</span>
        </div>
      </div>

      {items.length === 0 ? <EmptyState message="当前未配置预跑真实快照。现场演示仍可使用 fixture 或实时分析路径。" /> : (
        <section className="replay-grid" aria-label="可用预跑历史">
          {items.map((item) => (
            <article className="replay-card" key={item.run_id}>
              <div className="replay-card-top">
                <span><Fingerprint size={15} /> 历史证据快照</span>
                <time dateTime={item.finished_at ?? item.created_at}>{new Date(item.finished_at ?? item.created_at).toLocaleDateString("zh-CN")}</time>
              </div>
              <h2>{OFFLINE_PRESETS.find((preset) => preset.caseId === item.case_id)?.title ?? "美妆内容核验报告"}</h2>
              <dl>
                <div><dt>模型模块</dt><dd>{item.module_count}</dd></div>
                <div><dt>证据</dt><dd>{item.evidence_count} 条</dd></div>
                <div><dt>原始产物</dt><dd>{item.artifact_count} 份</dd></div>
                <div><dt>耗时</dt><dd>{item.duration_ms === null ? "未记录" : `${(item.duration_ms / 1000).toLocaleString("zh-CN", { maximumFractionDigits: 1 })} 秒`}</dd></div>
              </dl>
              <details className="technical-disclosure"><summary>查看记录编号与完整性信息</summary><div className="replay-hash"><span>案例 ID</span><code>{item.case_id}</code><span>运行 ID</span><code>{item.run_id}</code><span>snapshot sha256</span><code>{item.snapshot_sha256}</code></div></details>
              <button className="button primary" type="button" onClick={() => navigate(`/replays/${encodeURIComponent(item.run_id)}`)}>
                打开只读报告 <ArrowRight size={16} />
              </button>
            </article>
          ))}
        </section>
      )}
    </div>
  );
}
