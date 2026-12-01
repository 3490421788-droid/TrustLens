import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { getCase } from "../api/client";
import type { Evidence, Report } from "../api/types";
import { EvidenceExplorer } from "./EvidenceExplorer";

vi.mock("../api/client", async (original) => ({ ...await original<typeof import("../api/client")>(), getCase: vi.fn() }));
const report = { run_id: "run_1", case_id: "case_1" } as Report;
const evidence: Evidence = {
  schema_version: "1.1", evidence_id: "ev_1", case_id: "case_1", run_id: "run_1",
  dimension: "image_forensics", finding: "测试响应", created_at: "2026-10-15T00:00:00Z",
  producer: { method: "iml_vit_localization_v1", model_name: "IML-ViT", model_revision: "test", role: "test", preprocess_version: "test" },
  score: { raw_score: 0, calibrated_score: null, risk_score: 0, evidence_strength: "low", input_quality: "acceptable", threshold_version: "test" },
  provenance: { input_sha256: "a".repeat(64), source_refs: [], artifacts: [{ artifact_id: "mask", kind: "mask", path: "artifacts/mask.png", sha256: "b".repeat(64), media_type: "image/png" }] },
  localization: { target_type: "image", target_id: "img", coordinate_space: "original_image_px", mask_artifact_id: "mask", text_span: null, comment_ids: [], transform_chain: [] },
  relation: { status: "unknown", claim_ids: [] }, limitations: ["测试产物不代表真实检测"],
};

describe("evidence attachment preview", () => {
  it("uses the live attachment endpoint and recovers from a failed image", async () => {
    vi.mocked(getCase).mockRejectedValue(new Error("source unavailable"));
    render(<EvidenceExplorer report={report} evidence={[evidence]} replay={false} activeId="ev_1" onSelect={() => {}} />);
    const image = screen.getByRole("img", { name: "待核查区域标记" });
    expect(image).toHaveAttribute("src", "/api/runs/run_1/artifacts/ev_1/mask");
    fireEvent.error(image);
    expect(screen.queryByRole("img", { name: "待核查区域标记" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "重新读取附件" }));
    const retried = screen.getByRole("img", { name: "待核查区域标记" });
    expect(retried).toHaveAttribute("src", "/api/runs/run_1/artifacts/ev_1/mask?retry=1");
    fireEvent.load(retried);
    expect(screen.queryByText("正在读取证据附件…")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "查看原始附件" })).toHaveAttribute("href", "/api/runs/run_1/artifacts/ev_1/mask");
  });
  it("keeps historical attachments bound to the frozen replay", () => {
    render(<EvidenceExplorer report={report} evidence={[evidence]} replay activeId="ev_1" onSelect={() => {}} />);
    expect(screen.getByRole("img", { name: "待核查区域标记" })).toHaveAttribute("src", "/api/replays/run_1/artifacts/ev_1/mask");
  });
});
