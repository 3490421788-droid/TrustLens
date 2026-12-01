import { useEffect, useState } from "react";

import { getReport, getRun } from "../api/client";
import type { Report, Run } from "../api/types";

export const REPORT_HISTORY_KEY = "trustlens:report-runs:v1";
const CHANGED_EVENT = "trustlens:reports-changed";

// 只记住运行编号，报告、分数和时间每次从原 API 读取。
export function readReportIds(): string[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(REPORT_HISTORY_KEY) ?? "[]");
    return Array.isArray(value) ? [...new Set(value.filter((id): id is string => typeof id === "string" && /^[a-zA-Z0-9_-]{1,160}$/.test(id)))].slice(0, 12) : [];
  } catch { return []; }
}

export function rememberReport(runId: string) {
  if (!/^[a-zA-Z0-9_-]{1,160}$/.test(runId)) return;
  try {
    const ids = readReportIds();
    if (ids[0] === runId) return;
    localStorage.setItem(REPORT_HISTORY_KEY, JSON.stringify([runId, ...ids.filter((id) => id !== runId)].slice(0, 12)));
    window.dispatchEvent(new Event(CHANGED_EVENT));
  } catch { /* 浏览器禁用存储时，报告深层链接仍然有效。 */ }
}

export interface RecentReport { report: Report; run: Run | null }

export function useRecentReports(limit = 12) {
  const [revision, setRevision] = useState(0);
  const [state, setState] = useState<{ loading: boolean; items: RecentReport[]; unavailable: number }>({ loading: true, items: [], unavailable: 0 });
  useEffect(() => {
    function changed() { setRevision((value) => value + 1); }
    window.addEventListener(CHANGED_EVENT, changed);
    window.addEventListener("storage", changed);
    return () => { window.removeEventListener(CHANGED_EVENT, changed); window.removeEventListener("storage", changed); };
  }, []);
  useEffect(() => {
    let disposed = false;
    const ids = readReportIds().slice(0, limit);
    Promise.all(ids.map(async (id) => {
      const [report, run] = await Promise.allSettled([getReport(id), getRun(id)]);
      if (report.status !== "fulfilled" || report.value.run_id !== id) return null;
      return { report: report.value, run: run.status === "fulfilled" && run.value.run_id === id ? run.value : null };
    })).then((values) => {
      if (!disposed) setState({ loading: false, items: values.filter((item): item is RecentReport => item !== null), unavailable: values.filter((item) => item === null).length });
    });
    return () => { disposed = true; };
  }, [revision, limit]);
  return { ...state, retry: () => setRevision((value) => value + 1) };
}

export function reportDate(run: Run | null) {
  const value = run?.finished_at ?? run?.created_at;
  if (!value) return "未记录分析时间";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "未记录分析时间" : date.toLocaleString("zh-CN", { year: "numeric", month: "long", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });
}
