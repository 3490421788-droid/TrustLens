import type { Report, Run } from "../api/types";
import { reportDate } from "../data/reportHistory";
import { evidenceStrengthLabels, inputQualityLabels, verdictLabels } from "./labels";
import { meaningForReader } from "./reportPresentation";

export function ReportCover({ report, run, replay }: {
  report: Report; run: Run | null; replay: boolean;
}) {
  const isFixture = report.overall.fusion_version.startsWith("demo_fixture");
  const meaning = meaningForReader(report);
  return (
    <header className={`report-cover verdict-${report.overall.verdict}`} id="report-conclusion">
      <div className="report-cover-copy">
        <h1>美妆内容核验报告</h1>
        <div className="report-header-metadata"><span>{isFixture ? "固定演示报告" : replay ? "历史核验报告" : "本次核验结果"}</span><span>{reportDate(run)}</span></div>
        <h2>{verdictLabels[report.overall.verdict] ?? report.overall.verdict}</h2>
        <p>{meaning.description}</p>
        <div className="report-confidence"><span>现有依据 <strong>{evidenceStrengthLabels[report.overall.evidence_sufficiency]}</strong></span><span>材料状况 <strong>{inputQualityLabels[report.overall.input_quality]}</strong></span></div>
      </div>
      <div className="report-cover-guidance"><h3>{meaning.title}</h3><p>{isFixture ? "这是一份固定演示，供你了解如何阅读报告。" : "先看已查到的线索，再看哪些说法还缺依据。"}</p><a href="#next-steps-title" className="text-link">看看接下来能做什么</a></div>
    </header>
  );
}
