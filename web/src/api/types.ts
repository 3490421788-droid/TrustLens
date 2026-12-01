import type { components } from "./schema";

export type Case = components["schemas"]["Case"];
export type HealthResponse = components["schemas"]["HealthResponse"];
export type Run = components["schemas"]["Run"];
export type Report = components["schemas"]["Report"];
export type Evidence = components["schemas"]["Evidence"];
export type DimensionResult = components["schemas"]["DimensionResult"];

export interface ReplaySummary {
  run_id: string;
  case_id: string;
  created_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  module_count: number;
  evidence_count: number;
  artifact_count: number;
  snapshot_sha256: string;
  label: string;
}

export interface ReplayList {
  status: "ready" | "disabled";
  items: ReplaySummary[];
}

export interface ReplayPayload {
  label: string;
  run: Run;
  evidence: Evidence[];
  report: Report;
}
