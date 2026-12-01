import { render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { getRun } from "../api/client";
import type { Run } from "../api/types";
import { AnalysisPage } from "./AnalysisPage";

vi.mock("../api/client", () => ({ getRun: vi.fn() }));

const face: Run["modules"][number] = {
  module_name: "mediapipe_face", status: "skipped", started_at: null,
  finished_at: null, duration_ms: null, retry_count: 0, timeout_ms: 180000,
  model_profile: "not_applicable_single_image", failure_code: "FACE_PAIR_NOT_APPLICABLE",
  fallback_used: false, is_precomputed: false, output_evidence_ids: [],
};
const completed: Run["modules"][number] = {
  ...face, module_name: "cross_modal", status: "completed",
  started_at: "2026-10-15T00:00:00Z", finished_at: "2026-10-15T00:00:01Z",
  duration_ms: 1000, model_profile: "synthetic_test_only", failure_code: null,
  output_evidence_ids: ["ev_cross"],
};

function show(modules: Run["modules"]) {
  const run: Run = {
    schema_version: "1.0", run_id: "run_single", case_id: "case_single",
    runtime_profile: "local_fallback", status: "completed",
    created_at: "2026-10-15T00:00:00Z", started_at: "2026-10-15T00:00:00Z",
    finished_at: "2026-10-15T00:00:01Z", duration_ms: 1000,
    report_id: "report_single", failure_code: null, modules,
  };
  vi.mocked(getRun).mockResolvedValue(run);
  render(<MemoryRouter initialEntries={["/analysis/run_single"]}><Routes>
    <Route path="/analysis/:runId" element={<AnalysisPage />} />
  </Routes></MemoryRouter>);
}

beforeEach(() => { vi.clearAllMocks(); localStorage.clear(); });

describe("single-image module presentation (synthetic responses)", () => {
  it("does not count OCR extraction as completed claim verification", async () => {
    show([{ ...completed, module_name: "ppocr_v6" }, face, completed]);
    const claim = (await screen.findByText("功效宣称有没有可核验依据？")).closest("li")!;
    expect(within(claim).getByText("未执行／本轮未启用")).toBeInTheDocument();
    expect(within(claim).queryByText("已完成")).not.toBeInTheDocument();
  });

  it("shows completed claim verification when its actual module ran", async () => {
    show([{ ...completed, module_name: "ppocr_v6" }, { ...completed, module_name: "claim_verification_rag" }]);
    const claim = (await screen.findByText("功效宣称有没有可核验依据？")).closest("li")!;
    expect(within(claim).getByText("已完成")).toBeInTheDocument();
  });

  it.each(["FACE_PAIR_NOT_APPLICABLE", "FACE_PAIR_REQUIRED"])("shows legal %s as not applicable, while cross-modal completes", async (failure_code) => {
    show([{ ...face, failure_code }, completed]);
    expect(await screen.findByText("单图不适用／已跳过")).toBeInTheDocument();
    const cross = screen.getByText("图片与文字表达是否一致？").closest("li")!;
    expect(within(cross).getByText("已完成")).toBeInTheDocument();
    expect(screen.queryByText("未执行／上游不可用")).not.toBeInTheDocument();
  });

  it("retains completed independent visual checks", async () => {
    show([face, { ...completed, module_name: "iml_vit" }, completed]);
    expect(await screen.findByText("已完成／单图人脸比较不适用")).toBeInTheDocument();
  });

  it("does not relabel a real failure as not applicable", async () => {
    show([{ ...completed, module_name: "mediapipe_face", status: "failed", failure_code: "FACE_COUNT_UNSUPPORTED", output_evidence_ids: [] }]);
    expect(await screen.findByText("需要复核")).toBeInTheDocument();
    expect(screen.queryByText("单图不适用／已跳过")).not.toBeInTheDocument();
  });

  it.each([{ failure_code: "MODEL_NOT_AVAILABLE" }, { retry_count: 1 }, { fallback_used: true }])("does not relabel an invalid skip %j", async (change) => {
    show([{ ...face, ...change }]);
    expect(await screen.findByText("未执行／上游不可用")).toBeInTheDocument();
    expect(screen.queryByText("单图不适用／已跳过")).not.toBeInTheDocument();
  });
});
