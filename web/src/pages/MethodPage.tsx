import { ArrowUpRight, CheckCircle2, Database, FileJson2, FlaskConical, Scale, ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";

import { getHealth } from "../api/client";
import { describeError } from "../api/errors";
import type { HealthResponse } from "../api/types";
import { modelCatalog } from "../components/modelCatalog";

export function MethodPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  useEffect(() => {
    let disposed = false;
    getHealth()
      .then((value) => { if (!disposed) setHealth(value); })
      .catch((caught: unknown) => { if (!disposed) setHealthError(describeError(caught).message); });
    return () => { disposed = true; };
  }, []);

  const runtimeProfile = health?.profile ?? (healthError ? "unavailable" : "checking");
  const runtimeDetail = health
    ? health.profile === "local_fixture"
      ? "固定合法 Evidence 与 Report，仅用于接口联调"
      : "运行档来自后端健康接口；具体启用模块以本次 Run 台账为准"
    : "等待后端健康接口返回，当前不推断实际运行档";
  const facts = [
    { icon: FlaskConical, label: "运行档", value: runtimeProfile, detail: runtimeDetail },
    { icon: Database, label: "持久化", value: "SQLite", detail: "Case、Run、Evidence、Report 本地快照" },
    { icon: FileJson2, label: "合同", value: "6 contracts", detail: "Case、Run、Evidence、Report、Manifest 与 GroundTruth 均有机器合同" },
    { icon: Scale, label: "正式数据", value: "12 synthetic smoke", detail: "单一正类，只用于工程冒烟，不用于准确率证明" },
    { icon: ShieldAlert, label: "效果评测", value: "blocked", detail: "等待独立 test 金标准；准确率、F1 与 Pixel IoU 均未解锁" },
  ];

  return (
    <div className="page-stack method-page">
      <section className="method-introduction"><div><h1>开放的模型，<br />可追溯的判断。</h1><p>开源大模型负责理解与复核，检索和视觉模型提供线索。TrustLens 将它们组织成可以查看依据、了解边界的美妆核验流程。</p></div><div className="foundation-statement"><strong>Qwen3.5-9B</strong><span>正式应用主模型路线 · LoRA 适配</span><p>9B 用于训练与正式应用。<br />4B 用于本地联调与低显存保底。</p><p>9B 产品接入待完成；本次实际参与模型，以执行记录和证据为准。</p><a href="https://huggingface.co/Qwen/Qwen3.5-9B" target="_blank" rel="noreferrer" className="text-link">查看 9B 官方模型卡<ArrowUpRight size={16} /></a></div></section>

      <section className="open-model-section" aria-labelledby="open-model-title"><div className="section-intro"><div><h2 id="open-model-title">模型各有所长，证据一起核对。</h2><p>9B 为正式主模型路线，4B 为本地保底。以下分工不代表模型已在本次运行中启用，实际执行以报告为准。</p></div></div><div className="model-table">{modelCatalog.map((model) => <article key={model.name}><div><h3>{model.name}</h3><span>{model.license}</span></div><div><strong>{model.task}</strong><p>{model.detail}</p></div><div className="model-source-links"><a href={model.source} target="_blank" rel="noreferrer" aria-label={`查看 ${model.name} 官方来源`}>来源<ArrowUpRight size={15} /></a>{"otherSource" in model && <a href={model.otherSource} target="_blank" rel="noreferrer">AIDE 来源<ArrowUpRight size={15} /></a>}</div></article>)}</div><p className="license-note">代码或模型卡的开源许可，不等于全部权重与训练数据已获交付批准。模型清单目前保留 candidate 状态；权重、训练数据与再分发限制仍须逐项复核。</p></section>

      <div className="page-heading">
        <div><h2>当前运行边界</h2><p>了解这次演示的运行方式、可验证内容与适用范围。</p></div>
        <span className={`status-tag ${health ? "success" : "neutral"}`}>
          {health ? <><CheckCircle2 size={15} /> API 正常</> : healthError ? "API 未连接" : "检查 API"}
        </span>
      </div>

      <details className="technical-disclosure"><summary>查看运行、数据与评测状态</summary><div className="method-facts">
        {facts.map(({ icon: Icon, label, value, detail }) => (
          <div className="method-row" key={label}>
            <span className="method-icon"><Icon size={19} /></span>
            <div><span>{label}</span><strong>{value}</strong><p>{detail}</p></div>
          </div>
        ))}
      </div></details>

      <section className="plain-section">
        <h2>适用边界</h2>
        <div className="boundary-grid">
          <div><h3>当前可以证明</h3><ul><li>预置内容、分析与报告读取的应用闭环</li><li>八模块可在同一 Run 产出可追溯 Evidence</li><li>Evidence 引用与 Artifact SHA-256 可复核</li><li>加载、失败、冲突与证据不足状态可解释</li></ul></div>
          <div><h3>当前不能证明</h3><ul><li>未校准风险分数等同于造假概率</li><li>weak polygon 等同于像素级金标准</li><li>缺少检索依据就意味着依据不存在</li><li>尚未获批的模型精度、召回率或真实域泛化能力</li></ul></div>
        </div>
      </section>

      <section className="plain-section">
        <h2>数据与许可证</h2>
        <p>当前正式 smoke 数据来自仓库自建的 `synthetic_image_pairs_v1`，全部为合成正类。Image 2.5 试产数据保持隔离候选，不会自动进入正式 Manifest。正式提交前仍需按 DATA_CARD、MODEL_MANIFEST 和赛事验收清单复核数据来源、标签与开源运行模型许可证。</p>
        {health && <details className="technical-disclosure"><summary>查看服务返回的原始状态</summary><code className="health-line">GET /health → {JSON.stringify(health)}</code></details>}
        {healthError && <p className="inline-error">{healthError}</p>}
      </section>
    </div>
  );
}
