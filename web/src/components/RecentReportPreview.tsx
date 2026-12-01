import { ArrowRight } from "lucide-react";
import { Link } from "react-router-dom";

import { verdictLabels, evidenceStrengthLabels } from "./labels";
import { reportDate, useRecentReports } from "../data/reportHistory";

export function RecentReportPreview() {
  const { loading, items, unavailable, retry } = useRecentReports(1);
  const latest = items[0];
  return (
    <section className="recent-report-preview" aria-labelledby="recent-report-title">
      <div><h2 id="recent-report-title">把每次判断，<br />留成一份依据。</h2><p>回到报告，继续查看发现与下一步建议。</p></div>
      {loading ? <div className="preview-content" role="status"><p>正在读取最近的核验记录…</p></div> : latest ? <div className="preview-content"><h3>{verdictLabels[latest.report.overall.verdict] ?? latest.report.overall.verdict}</h3><p>证据充分度 {evidenceStrengthLabels[latest.report.overall.evidence_sufficiency]} · {reportDate(latest.run)}</p><span className="report-identity">{latest.report.overall.fusion_version.startsWith("demo_fixture") ? "固定演示报告 · 非真实模型结果" : "本次核验结果"}</span><Link className="text-link" to={`/reports/${encodeURIComponent(latest.report.run_id)}`}>继续阅读报告<ArrowRight size={17} /></Link></div>
        : <div className="preview-content"><h3>{unavailable > 0 ? "这份记录暂时无法取回。" : "你的第一份报告，从一次核验开始。"}</h3><p>{unavailable > 0 ? "浏览器保留了记录编号。连接原核验服务后，可以重新读取。" : "完成一次内容核验，留下结论、证据和可以行动的建议。"}</p>{unavailable > 0 ? <button className="text-button" type="button" onClick={retry}>重新读取<ArrowRight size={17} /></button> : <Link className="text-link" to="/analyze">开始第一次核验<ArrowRight size={17} /></Link>}</div>}
    </section>
  );
}
