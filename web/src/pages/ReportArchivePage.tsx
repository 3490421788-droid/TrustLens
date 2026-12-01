import { ArrowRight, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";

import { verdictLabels, evidenceStrengthLabels } from "../components/labels";
import { reportDate, useRecentReports } from "../data/reportHistory";
import { meaningForReader } from "../components/reportPresentation";

export function ReportArchivePage() {
  const { items, loading, unavailable, retry } = useRecentReports();
  return (
    <div className="page-stack report-archive-page">
      <header className="archive-intro"><h1>你的核验档案</h1><p>把结论留在这里，把依据带回下一次选择。<br />回看你在这台设备打开过的核验报告。</p></header>
      {loading ? <p role="status">正在读取报告…</p> : items.length === 0 ? <section className="archive-empty"><span className="archive-empty-word" lang="en">A clearer beginning.</span><h2>{unavailable > 0 ? "原来的记录，还需要重新连接。" : "第一份报告，还在等一次开始。"}</h2><p>{unavailable > 0 ? "报告记录已保留。服务恢复后，可以重新读取。" : "完成一次内容核验，留下判断、证据与下一步建议。你的第一份报告会从这里开始。"}</p><Link className="button primary" to="/analyze">开始内容核验<ArrowRight size={17} /></Link></section> : <section className="recent-report-list" aria-label="本浏览器最近的核验报告">{items.map(({ report, run }) => <article key={report.run_id}><div><h2>{verdictLabels[report.overall.verdict] ?? report.overall.verdict}</h2><p>{reportDate(run)} · 证据充分度 {evidenceStrengthLabels[report.overall.evidence_sufficiency]}</p><span>{report.overall.fusion_version.startsWith("demo_fixture") ? "固定演示 · 不代表真实模型判断" : "核验报告"}</span></div><div className="archive-reading-state"><strong>{meaningForReader(report).title}</strong><span>查看具体依据与检查范围</span></div><Link className="text-link" to={`/reports/${encodeURIComponent(report.run_id)}`} aria-label={`查看报告 ${report.run_id}`}>阅读报告<ArrowUpRight size={18} /></Link></article>)}</section>}
      {unavailable > 0 && <div className="archive-unavailable" role="status"><span>{unavailable} 份记录暂时无法取回，原编号已保留。</span><button className="text-button" type="button" onClick={retry}>重新读取</button></div>}
      <section className="archive-frozen-entry"><div><h2>看看历史核验案例</h2><p>这些案例保留了当时的结论与证据，阅读时无需重新分析。</p></div><Link className="text-link" to="/replays">查看历史案例<ArrowRight size={17} /></Link></section>
    </div>
  );
}
