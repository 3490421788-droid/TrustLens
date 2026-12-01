import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import * as api from "./api/client";
import type { Evidence, Report, Run } from "./api/types";
import { buildRealCase } from "./fixtures/case";

vi.mock("./api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/client")>();
  return {
    ...actual,
    createCase: vi.fn(),
    analyzeCase: vi.fn(),
    getRun: vi.fn(),
    getReport: vi.fn(),
    getEvidence: vi.fn(),
    getReplays: vi.fn(),
    getReplay: vi.fn(),
    getHealth: vi.fn(),
    getDatasetCase: vi.fn(),
    getCase: vi.fn(),
  };
});

const completedRun: Run = {
  schema_version: "1.0",
  run_id: "run_fixture_1",
  case_id: "fixture_case_1",
  status: "completed",
  runtime_profile: "local_fixture",
  created_at: "2026-08-07T00:00:00Z",
  started_at: "2026-08-07T00:00:00Z",
  finished_at: "2026-08-07T00:00:00.025Z",
  duration_ms: 25,
  report_id: "report_fixture_1",
  failure_code: null,
  modules: [{
    module_name: "fixture_image_forensics",
    status: "completed",
    started_at: "2026-08-07T00:00:00Z",
    finished_at: "2026-08-07T00:00:00.025Z",
    duration_ms: 25,
    retry_count: 0,
    timeout_ms: 1000,
    model_profile: "demo_fixture",
    failure_code: null,
    fallback_used: false,
    is_precomputed: true,
    output_evidence_ids: ["evidence_fixture_1"],
  }],
};

const report: Report = {
  schema_version: "1.0",
  report_id: "report_fixture_1",
  case_id: "fixture_case_1",
  run_id: "run_fixture_1",
  overall: {
    verdict: "insufficient",
    risk_score: 0.25,
    evidence_sufficiency: "low",
    input_quality: "acceptable",
    fusion_version: "demo_fixture_v1",
  },
  dimensions: [
    { dimension: "claim_verification", status: "unavailable", risk_score: null, evidence_ids: [], summary: "未执行宣称检索。", limitations: ["当前不可用"] },
    { dimension: "image_forensics", status: "completed", risk_score: 0.25, evidence_ids: ["evidence_fixture_1"], summary: "仅用于 demo_fixture 接口联调。", limitations: ["未读取图片内容"] },
    { dimension: "review_forensics", status: "unavailable", risk_score: null, evidence_ids: [], summary: "未提供评论输入。", limitations: ["当前不可用"] },
    { dimension: "cross_modal", status: "unavailable", risk_score: null, evidence_ids: [], summary: "未执行跨模态分析。", limitations: ["当前不可用"] },
  ],
  supporting_evidence_ids: ["evidence_fixture_1"],
  conflicting_evidence_ids: [],
  missing_information: ["真实模型输出"],
  recommendations: ["接入正式模型后重新分析"],
  limitations: ["固定演示结果，不代表真实模型判断"],
  duration_ms: 25,
};

const evidence = {
  schema_version: "1.1",
  evidence_id: "evidence_fixture_1",
  case_id: "fixture_case_1",
  run_id: "run_fixture_1",
  dimension: "image_manipulation",
  finding: "固定演示 Evidence",
  producer: {
    method: "demo_fixture_v1",
    model_name: "Fixture Adapter",
    model_revision: "fixture-1",
    role: "demo_fixture",
    preprocess_version: "none",
  },
  score: {
    raw_score: 0.25,
    calibrated_score: null,
    risk_score: 0.25,
    evidence_strength: "low",
    input_quality: "acceptable",
    threshold_version: "fixture-v1",
  },
  localization: {
    target_type: "image",
    target_id: "img_02",
    coordinate_space: "original_image_px",
    mask_artifact_id: null,
    text_span: null,
    comment_ids: [],
    transform_chain: [],
  },
  relation: { status: "unknown", claim_ids: [] },
  provenance: { input_sha256: "b".repeat(64), artifacts: [], source_refs: [] },
  limitations: ["固定演示结果"],
  created_at: "2026-08-07T00:00:00Z",
} as Evidence;

const coSpyEvidence: Evidence = {
  ...evidence,
  evidence_id: "evidence_co_spy_1",
  finding: "CO-SPY 输出未校准排序分。",
  producer: {
    ...evidence.producer,
    method: "co_spy_progan_fusion_v1",
    model_name: "CO-SPY",
    role: "aigc_image_detection",
  },
  score: { ...evidence.score, risk_score: 0.81, calibrated_score: null },
  relation: { status: "supports", claim_ids: [] },
};

const aideEvidence: Evidence = {
  ...evidence,
  evidence_id: "evidence_aide_1",
  finding: "AIDE 输出未校准排序分。",
  producer: {
    ...evidence.producer,
    method: "aide_progan_classifier_v1",
    model_name: "AIDE",
    role: "aigc_image_detection",
  },
  score: { ...evidence.score, risk_score: 0.72, calibrated_score: null },
  relation: { status: "supports", claim_ids: [] },
};

const reviewEvidence: Evidence = {
  ...evidence,
  evidence_id: "evidence_review_1",
  dimension: "review_forensics",
  finding: "定位到两条规范化重复评论。",
  producer: {
    ...evidence.producer,
    method: "bge_m3_hdbscan_review_forensics_v1",
    model_name: "BGE-M3 + HDBSCAN",
    role: "review_template_and_behavior_signal",
  },
  localization: {
    ...evidence.localization,
    target_type: "comment",
    target_id: "c001",
    comment_ids: ["c001", "c002"],
    transform_chain: [{
      operation: "custom",
      name: "review_signal_presentation",
      parameters: {
        scope: "candidate_signals",
        highlight_comment_ids: ["c001", "c002"],
        reasons: [{ code: "normalized_text_repetition", comment_ids: ["c001", "c002"] }],
      },
    }],
  },
  relation: { status: "supports", claim_ids: [] },
};

describe("brand and verification workflow", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    sessionStorage.clear();
    vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    vi.mocked(api.createCase).mockImplementation(async (value) => value);
    vi.mocked(api.analyzeCase).mockResolvedValue(completedRun);
    vi.mocked(api.getRun).mockResolvedValue(completedRun);
    vi.mocked(api.getReport).mockResolvedValue(report);
    vi.mocked(api.getEvidence).mockResolvedValue([evidence]);
    vi.mocked(api.getReplays).mockResolvedValue({
      status: "ready",
      items: [{
        run_id: "run_fixture_1",
        case_id: "fixture_case_1",
        created_at: "2026-08-07T00:00:00Z",
        finished_at: "2026-08-07T00:00:00.025Z",
        duration_ms: 25,
        module_count: 1,
        evidence_count: 1,
        artifact_count: 0,
        snapshot_sha256: "a".repeat(64),
        label: "预跑真实快照，不是现场推理",
      }],
    });
    vi.mocked(api.getReplay).mockResolvedValue({
      label: "预跑真实快照，不是现场推理",
      run: { ...completedRun, runtime_profile: "local_fallback" },
      report: { ...report, overall: { ...report.overall, fusion_version: "int_m2_real_v1" } },
      evidence: [{ ...evidence, producer: { ...evidence.producer, role: "aigc_image_detection" } }],
    });
    vi.mocked(api.getHealth).mockResolvedValue({ status: "ok", profile: "local_fixture", database: "ok" });
    vi.mocked(api.getDatasetCase).mockImplementation(async (caseId) => ({
      ...buildRealCase(),
      case_id: caseId,
    }));
    vi.mocked(api.getCase).mockImplementation(async (caseId) => ({
      ...buildRealCase(),
      case_id: caseId,
    }));
  });

  it("creates the fixture case and opens the completed run", async () => {
    render(<MemoryRouter initialEntries={["/examples"]}><App /></MemoryRouter>);

    expect(screen.getByRole("heading", { name: "从一条内容开始。" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByRole("button", { name: "开始核验" })[0]).toBeEnabled());
    await userEvent.click(screen.getAllByRole("button", { name: "开始核验" })[0]);

    await waitFor(() => expect(api.createCase).toHaveBeenCalledTimes(1));
    expect(api.analyzeCase).toHaveBeenCalledTimes(1);
    expect(await screen.findByRole("heading", { name: "已完成" })).toBeInTheDocument();
    expect(screen.getByText(/Fallback：否/)).toBeInTheDocument();
    expect(screen.getByText("evidence_fixture_1")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "四个核验问题的执行状态" })).toBeInTheDocument();
    expect(screen.getByText("查看完整运行与模块详情", { selector: "summary" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /查看核验报告/ })).toBeInTheDocument();
  });

  it("starts with the splash, enters the brand home and opens the original case workflow", async () => {
    render(<MemoryRouter initialEntries={["/"]}><App /></MemoryRouter>);
    expect(screen.getByRole("heading", { name: "Beauty, in clarity." })).toBeInTheDocument();
    expect(api.analyzeCase).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "点击任意位置进入探索" }));
    expect(await screen.findByRole("heading", { name: /美，值得.*认真相信/ })).toBeInTheDocument();
    expect(sessionStorage.getItem("trustlens:explored:v1")).toBe("yes");
    await userEvent.click(screen.getAllByRole("link", { name: "开始内容核验" })[0]);
    expect(await screen.findByRole("heading", { name: "从一条内容开始。" })).toBeInTheDocument();
    expect(api.analyzeCase).not.toHaveBeenCalled();
  });

  it("shows an honest report empty state before a first analysis", async () => {
    render(<MemoryRouter initialEntries={["/reports"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "第一份报告，还在等一次开始。" })).toBeInTheDocument();
    expect(api.getReport).not.toHaveBeenCalled();
    expect(screen.queryByText(/100 风险指数/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("link", { name: "开始内容核验" }));
    expect(await screen.findByRole("heading", { name: "从一条内容开始。" })).toBeInTheDocument();
  });
  it("enters home from the splash background while preserving footer link navigation", async () => {
    const first = render(<MemoryRouter initialEntries={["/splash"]}><App /></MemoryRouter>);
    await userEvent.click(screen.getByText("发现肌肤的光"));
    expect(await screen.findByRole("heading", { name: /美，值得.*认真相信/ })).toBeInTheDocument();
    first.unmount();
    render(<MemoryRouter initialEntries={["/splash"]}><App /></MemoryRouter>);
    await userEvent.click(screen.getByRole("link", { name: "基于开源大模型" }));
    expect(await screen.findByRole("heading", { name: /开放的模型/ })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /美，值得/ })).not.toBeInTheDocument();
  });

  it("reads actual report data for a remembered run and keeps the report deep link", async () => {
    localStorage.setItem("trustlens:report-runs:v1", JSON.stringify(["run_fixture_1"]));
    render(<MemoryRouter initialEntries={["/reports"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "证据不足" })).toBeInTheDocument();
    expect(screen.queryByText("25")).not.toBeInTheDocument();
    expect(screen.getByText("先核对依据，再作判断")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("link", { name: "查看报告 run_fixture_1" }));
    expect(await screen.findByRole("heading", { name: "美妆内容核验报告" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "点击任意位置进入探索" })).not.toBeInTheDocument();
  });

  it("keeps unavailable history IDs and offers a real retry", async () => {
    localStorage.setItem("trustlens:report-runs:v1", JSON.stringify(["run_fixture_1"]));
    vi.mocked(api.getReport).mockRejectedValueOnce(new Error("service disconnected"));
    render(<MemoryRouter initialEntries={["/reports"]}><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "原来的记录，还需要重新连接。" })).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem("trustlens:report-runs:v1")!)).toEqual(["run_fixture_1"]);
    await userEvent.click(screen.getByRole("button", { name: "重新读取" }));
    expect(await screen.findByRole("heading", { name: "证据不足" })).toBeInTheDocument();
  });

  it("loads and switches among four offline real-model input presets", async () => {
    vi.mocked(api.getHealth).mockResolvedValue({ status: "ok", profile: "local_fallback", database: "ok" });
    render(<MemoryRouter initialEntries={["/examples"]}><App /></MemoryRouter>);

    expect(await screen.findByRole("heading", { name: "离线预置案例" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /case_smoke_/ })).toHaveLength(4);
    await waitFor(() => expect(api.getDatasetCase).toHaveBeenCalledWith("case_smoke_001"));

    await userEvent.click(screen.getByRole("button", { name: /虚构临床语境/ }));
    await waitFor(() => expect(api.getDatasetCase).toHaveBeenLastCalledWith("case_smoke_012"));
    expect(screen.getByText("case_smoke_012", { selector: ".definition-grid code" })).toBeInTheDocument();
    expect(screen.getByText(/预置输入 ≠ 预跑结果|不代表已预跑结果/)).toBeInTheDocument();
  });

  it("retries a failed preset load without starting analysis", async () => {
    vi.mocked(api.getHealth).mockResolvedValue({ status: "ok", profile: "local_fallback", database: "ok" });
    vi.mocked(api.getDatasetCase)
      .mockRejectedValueOnce(new Error("missing preset"))
      .mockResolvedValueOnce({ ...buildRealCase(), case_id: "case_smoke_001" });
    render(<MemoryRouter initialEntries={["/examples"]}><App /></MemoryRouter>);

    expect(await screen.findByRole("alert")).toHaveTextContent("发生未知错误");
    expect(screen.getAllByRole("button", { name: "开始核验" }).every((button) => button.hasAttribute("disabled"))).toBe(true);
    await userEvent.click(screen.getByRole("button", { name: "重新尝试" }));

    await waitFor(() => expect(api.getDatasetCase).toHaveBeenCalledTimes(2));
    expect(api.analyzeCase).not.toHaveBeenCalled();
    expect(await screen.findByText("case_smoke_001", { selector: ".definition-grid code" })).toBeInTheDocument();
  });

  it("distinguishes a fallback-completed run from a clean completion", async () => {
    vi.mocked(api.getRun).mockResolvedValue({
      ...completedRun,
      modules: completedRun.modules.map((module) => ({
        ...module,
        status: "fallback_completed",
        fallback_used: true,
      })),
    });

    render(<MemoryRouter initialEntries={["/analysis/run_fixture_1"]}><App /></MemoryRouter>);

    expect(await screen.findByText("降级完成")).toBeInTheDocument();
    expect(screen.getByText(/Fallback：是/)).toBeInTheDocument();
    expect(screen.getByText("运行已降级完成")).toBeInTheDocument();
    expect(screen.getByText(/核对证据限制后再作判断/)).toBeInTheDocument();
  });

  it("does not present a failed run as successful", async () => {
    vi.mocked(api.getRun).mockResolvedValue({
      ...completedRun,
      status: "failed",
      report_id: null,
      failure_code: "MODEL_FAILURE",
      modules: [{
        ...completedRun.modules[0],
        status: "failed",
        failure_code: "MODEL_FAILURE",
        fallback_used: false,
        output_evidence_ids: [],
      }],
    });

    render(<MemoryRouter initialEntries={["/analysis/run_fixture_1"]}><App /></MemoryRouter>);

    expect(await screen.findByRole("heading", { name: "失败" })).toBeInTheDocument();
    expect(screen.getByText("本次运行失败，未生成可读取报告。")).toBeInTheDocument();
    expect(screen.queryByText("运行已完成")).not.toBeInTheDocument();
  });

  it("labels completed fixture checks as demonstrations rather than pending models", async () => {
    render(<MemoryRouter initialEntries={["/analysis/run_fixture_1"]}><App /></MemoryRouter>);
    expect(await screen.findAllByText("固定演示／未运行模型")).toHaveLength(4);
    expect(screen.queryByText("等待中")).not.toBeInTheDocument();
  });

  it("does not leave disabled modules waiting after a real run is terminal", async () => {
    vi.mocked(api.getRun).mockResolvedValue({ ...completedRun, runtime_profile: "local_fallback", modules: [] });
    render(<MemoryRouter initialEntries={["/analysis/run_fixture_1"]}><App /></MemoryRouter>);
    expect(await screen.findAllByText("未执行／本轮未启用")).toHaveLength(4);
    expect(screen.queryByText("等待中")).not.toBeInTheDocument();
  });

  it("shows a skipped cross-modal check as unavailable instead of completed", async () => {
    vi.mocked(api.getRun).mockResolvedValue({
      ...completedRun,
      runtime_profile: "local_fallback",
      status: "partial_failed",
      modules: [
        {
          ...completedRun.modules[0],
          module_name: "mediapipe_face",
          status: "failed",
          failure_code: "FACE_COUNT_UNSUPPORTED",
          output_evidence_ids: [],
        },
        {
          ...completedRun.modules[0],
          module_name: "cross_modal",
          status: "skipped",
          failure_code: "UPSTREAM_FACE_UNAVAILABLE",
          output_evidence_ids: [],
        },
      ],
    });

    render(<MemoryRouter initialEntries={["/analysis/run_fixture_1"]}><App /></MemoryRouter>);

    const crossModalTitle = await screen.findByText("图片与文字表达是否一致？");
    const crossModalRow = crossModalTitle.closest("li");
    expect(crossModalRow).toHaveTextContent("未执行／上游不可用");
    expect(crossModalRow).toHaveClass("unavailable");
    expect(crossModalRow).not.toHaveClass("done");
  });

  it("renders the fixture report without calling risk a fraud probability", async () => {
    render(<MemoryRouter initialEntries={["/reports/run_fixture_1"]}><App /></MemoryRouter>);

    expect(await screen.findByRole("heading", { name: "证据不足" })).toBeInTheDocument();
    expect(screen.queryByLabelText("风险指数 25 / 100")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "先核对依据，再作判断" })).toBeVisible();
    expect(screen.getByText(/不是“造假概率”/)).toBeInTheDocument();
    expect(screen.getByText("evidence_fixture_1", { selector: ".evidence-detail-heading code" })).not.toBeVisible();
    expect(screen.getAllByText("Fixture Adapter").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("heading", { name: "这份报告最重要的发现" })).toBeInTheDocument();
    expect(
      screen.getByText(/查看检测方法与原始记录/, { selector: "summary" }),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByText(/查看检测方法与原始记录/, { selector: "summary" }));
    expect(screen.getByText("evidence_fixture_1", { selector: ".evidence-detail-heading code" })).toBeVisible();
    await userEvent.click(screen.getByText("证据追问与角色行动", { selector: "summary" }));
    expect(screen.getByRole("heading", { name: "证据追问与角色行动" })).toBeInTheDocument();
    expect(screen.getByText("请补充可核验的真实模型输出。")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "消费者" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "平台审核员" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "品牌与创作者" })).toBeInTheDocument();
    expect(screen.getByText("不要把风险指数当作造假概率或购买结论")).toBeInTheDocument();
  });

  it("renders multiple image evidence and traceable review highlights", async () => {
    vi.mocked(api.getReport).mockResolvedValue({
      ...report,
      overall: { ...report.overall, fusion_version: "int_m2_aigc_review_rules_v1" },
      dimensions: report.dimensions.map((item) => {
        if (item.dimension === "image_forensics") {
          return { ...item, evidence_ids: [evidence.evidence_id, coSpyEvidence.evidence_id, aideEvidence.evidence_id] };
        }
        if (item.dimension === "review_forensics") {
          return { ...item, status: "completed", risk_score: 0.55, evidence_ids: [reviewEvidence.evidence_id] };
        }
        return item;
      }),
    });
    vi.mocked(api.getEvidence).mockResolvedValue([evidence, coSpyEvidence, aideEvidence, reviewEvidence]);

    render(<MemoryRouter initialEntries={["/reports/run_fixture_1"]}><App /></MemoryRouter>);

    expect((await screen.findAllByText("CO-SPY")).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("evidence_co_spy_1")).not.toBeVisible();
    await userEvent.click(screen.getByText(/查看检测方法与原始记录/, { selector: "summary" }));
    expect(screen.getAllByText("AIDE").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("BGE-M3 + HDBSCAN").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("未校准排序分").length).toBeGreaterThanOrEqual(4);
    expect(screen.getAllByText("支持风险信号")).toHaveLength(3);
    expect(screen.getByText("评论待核查定位")).toBeInTheDocument();
    expect(screen.getByText("normalized_text_repetition · c001, c002")).toBeInTheDocument();
    expect(screen.getByText("evidence_co_spy_1")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: /评论模式.*定位到两条/ }));
    const locatedComment = await screen.findByText("效果太好了，已经准备下单。");
    expect(locatedComment.closest("article")).toHaveClass("highlighted-comment");
  });

  it("opens a verified pre-run report from the visible history entry", async () => {
    render(<MemoryRouter initialEntries={["/replays"]}><App /></MemoryRouter>);

    expect(await screen.findByRole("heading", { name: "预跑历史" })).toBeInTheDocument();
    expect(screen.getByText("预跑真实快照，不是现场推理")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /打开只读报告/ }));

    expect(await screen.findByRole("heading", { name: "证据不足" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("预跑真实快照，不是现场推理");
    await userEvent.click(screen.getByText("查看本次核验的范围与方法", { selector: "summary" }));
    expect(screen.getByRole("heading", { name: "完整执行记录" })).toBeVisible();
    expect(screen.getAllByText("evidence_fixture_1").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/Fallback：否/)).toBeInTheDocument();
    expect(api.getReplay).toHaveBeenCalledWith("run_fixture_1");
    expect(api.getReport).not.toHaveBeenCalled();
    expect(api.getCase).not.toHaveBeenCalled();
    expect(screen.getByText("这是一份历史证据快照")).toBeInTheDocument();
  });

  it("turns conflicting evidence into an explicit manual-review question", async () => {
    vi.mocked(api.getReport).mockResolvedValue({
      ...report,
      supporting_evidence_ids: [],
      conflicting_evidence_ids: [evidence.evidence_id],
      missing_information: [],
    });
    render(<MemoryRouter initialEntries={["/reports/run_fixture_1"]}><App /></MemoryRouter>);

    expect(await screen.findByText(`请人工复核冲突证据：${evidence.evidence_id}。`)).toBeInTheDocument();
    expect(screen.getAllByText("核对原始材料与 Evidence 引用")).toHaveLength(2);
  });

  it("shows the method boundary and live health state", async () => {
    vi.mocked(api.getHealth).mockResolvedValue({ status: "ok", profile: "local_fallback", database: "ok" });
    render(<MemoryRouter initialEntries={["/method"]}><App /></MemoryRouter>);

    expect(screen.getByRole("heading", { name: "当前运行边界" })).toBeInTheDocument();
    expect(await screen.findByText("API 正常")).toBeInTheDocument();
    expect(screen.getByText("本机实时核验")).toBeInTheDocument();
    expect(screen.getAllByText("local_fallback").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("blocked")).toBeInTheDocument();
    expect(screen.getByText(/准确率、F1 与 Pixel IoU 均未解锁/)).toBeInTheDocument();
    expect(screen.getByText(/尚未获批的模型精度/)).toBeInTheDocument();
  });
});
