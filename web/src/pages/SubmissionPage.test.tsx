import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../api/client";
import type { HealthResponse, Run } from "../api/types";
import { getSubmission } from "../data/submission";
import { SubmissionPage } from "./SubmissionPage";

vi.mock("../api/client", async (original) => ({ ...await original<typeof import("../api/client")>(), getHealth: vi.fn(), getCase: vi.fn(), uploadCase: vi.fn(), analyzeCase: vi.fn() }));
const run: Run = { schema_version: "1.0", run_id: "run_uploaded", case_id: "", status: "completed", runtime_profile: "local_fixture", created_at: "2026-10-13T00:00:00Z", started_at: null, finished_at: null, duration_ms: null, report_id: null, failure_code: null, modules: [] };
function Destination() { const location = useLocation(); return <p>已打开 {location.pathname}</p>; }
function mount() { render(<MemoryRouter initialEntries={["/analyze"]}><Routes><Route path="/analyze" element={<SubmissionPage />} /><Route path="/analysis/:id" element={<Destination />} /></Routes></MemoryRouter>); }
async function fillMaterial() {
  const user = userEvent.setup();
  await user.upload(screen.getByLabelText(/使用前图片/), new File(["before"], "before.png", { type: "image/png" }));
  await user.upload(screen.getByLabelText(/使用后图片/), new File(["after"], "after.png", { type: "image/png" }));
  await user.type(screen.getByLabelText(/帖子原文或功效宣称/), "连续使用7天，细纹消失。");
  return user;
}
beforeEach(() => {
  vi.clearAllMocks(); sessionStorage.clear();
  vi.stubGlobal("crypto", { randomUUID: () => "12345678-1234-1234-1234-123456789abc", subtle: { digest: vi.fn().mockResolvedValue(new Uint8Array(32).buffer) } });
  vi.mocked(api.getHealth).mockResolvedValue({ profile: "local_fixture" } as HealthResponse);
  vi.mocked(api.uploadCase).mockImplementation(async (value) => value);
  vi.mocked(api.analyzeCase).mockImplementation(async (id) => ({ ...run, case_id: id }));
});
afterEach(() => { vi.unstubAllGlobals(); sessionStorage.clear(); });

describe("user submission workflow", () => {
  it("stops missing material before any upload and keeps the demo entry", async () => {
    mount();
    await userEvent.click(await screen.findByRole("button", { name: "提交并开始核验" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("请选择使用前和使用后");
    expect(api.uploadCase).not.toHaveBeenCalled();
    expect(screen.getByRole("link", { name: /体验演示案例/ })).toHaveAttribute("href", "/examples");
  });
  it("uploads original material and comments without putting user questions into evidence", async () => {
    mount(); const user = await fillMaterial();
    await user.type(screen.getByLabelText("粘贴评论，一行一条"), "好用\n还是想观察");
    await user.click(screen.getByRole("radio", { name: "重点看评论" }));
    await user.type(screen.getByLabelText(/特别想核对的地方/), "这些评论有没有重复？");
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    expect(await screen.findByText("已打开 /analysis/run_uploaded")).toBeInTheDocument();
    const uploaded = vi.mocked(api.uploadCase).mock.calls[0][0];
    expect(uploaded.comments.map((value) => value.text)).toEqual(["好用", "还是想观察"]);
    expect(uploaded.comments[0]).toMatchObject({ timestamp: null, rating: null, account_id_hash: null });
    expect(JSON.stringify(uploaded)).not.toContain("这些评论");
    expect(getSubmission(run.run_id, uploaded.case_id)).toMatchObject({ focus: "comment", note: "这些评论有没有重复？" });
    expect(api.analyzeCase).toHaveBeenCalledWith(uploaded.case_id);
  });
  it("retries analysis with the saved Case without uploading twice", async () => {
    vi.mocked(api.analyzeCase).mockRejectedValueOnce(new api.ApiClientError("MODEL_NOT_AVAILABLE", "not ready", 503));
    mount(); const user = await fillMaterial();
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("无需重新上传");
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    await screen.findByText("已打开 /analysis/run_uploaded");
    expect(api.uploadCase).toHaveBeenCalledTimes(1);
    expect(api.analyzeCase).toHaveBeenCalledTimes(2);
  });
  it("creates a new upload after changing saved source material", async () => {
    vi.mocked(api.analyzeCase).mockRejectedValueOnce(new Error("暂时无法核验"));
    mount(); const user = await fillMaterial();
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    await screen.findByRole("alert");
    await user.type(screen.getByLabelText(/帖子原文或功效宣称/), "补充原文");
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    await screen.findByText("已打开 /analysis/run_uploaded");
    expect(api.uploadCase).toHaveBeenCalledTimes(2);
    expect(vi.mocked(api.uploadCase).mock.calls[1][0].post.content).toContain("补充原文");
  });
  it("refuses to analyze a mismatched upload receipt", async () => {
    vi.mocked(api.uploadCase).mockImplementation(async (value) => ({ ...value, case_id: "someone_else" }));
    mount(); const user = await fillMaterial();
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("材料身份");
    expect(api.analyzeCase).not.toHaveBeenCalled();
  });
  it("recovers an interrupted upload only after checking the saved material", async () => {
    vi.mocked(api.uploadCase).mockImplementation(async (value) => {
      vi.mocked(api.getCase).mockResolvedValue(value);
      throw new api.ApiClientError("CASE_ALREADY_EXISTS", "already exists", 409);
    });
    mount(); const user = await fillMaterial();
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    await screen.findByText("已打开 /analysis/run_uploaded");
    expect(api.getCase).toHaveBeenCalledWith(vi.mocked(api.uploadCase).mock.calls[0][0].case_id);
  });
  it("refuses a receipt that changed the submitted comments", async () => {
    vi.mocked(api.uploadCase).mockImplementation(async (value) => ({ ...value, comments: [] }));
    mount(); const user = await fillMaterial();
    await user.type(screen.getByLabelText("粘贴评论，一行一条"), "原始评论");
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("材料身份");
    expect(api.analyzeCase).not.toHaveBeenCalled();
  });
  it("lets users reconnect an unavailable service", async () => {
    vi.mocked(api.getHealth).mockRejectedValueOnce(new Error("offline"));
    mount();
    await userEvent.click(await screen.findByRole("button", { name: "重新连接" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "提交并开始核验" })).toBeEnabled());
    expect(api.getHealth).toHaveBeenCalledTimes(2);
  });
  it("imports CSV metadata and replaces pasted comments without sending raw accounts", async () => {
    mount(); const user = await fillMaterial();
    await user.type(screen.getByLabelText("粘贴评论，一行一条"), "不要提交这条旧内容");
    await user.click(screen.getByText("导入带时间或评分的 CSV 评论", { exact: true }));
    await user.upload(screen.getByLabelText("选择 CSV 文件"), new File(["text,timestamp,rating,account\n原始评价,2026-10-13 10:30,4,raw-account-123"], "comments.csv", { type: "text/csv" }));
    await screen.findByText("已导入 comments.csv");
    await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
    await screen.findByText("已打开 /analysis/run_uploaded");
    const uploaded = vi.mocked(api.uploadCase).mock.calls[0][0];
    expect(uploaded.comments).toHaveLength(1);
    expect(uploaded.comments[0]).toMatchObject({ text: "原始评价", timestamp: "2026-10-13T02:30:00.000Z", rating: 4, account_id_hash: `sha256:${"00".repeat(32)}` });
    expect(JSON.stringify(uploaded)).not.toContain("raw-account-123");
  });
});


it("offers single-image submission and invalidates an old pair receipt when switching", async () => {
  vi.mocked(api.analyzeCase).mockRejectedValueOnce(new Error("暂时无法核验"));
  mount(); const user = await fillMaterial();
  await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
  await screen.findByRole("alert");
  await user.click(screen.getByRole("radio", { name: "单图核验" }));
  expect(screen.queryByLabelText(/使用前图片/)).not.toBeInTheDocument();
  expect(screen.getByLabelText("待核验图片必填", { exact: true })).toBeInTheDocument();
  expect(screen.queryByText(/添加补充图片/)).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "提交并开始核验" }));
  await screen.findByText("已打开 /analysis/run_uploaded");
  expect(api.uploadCase).toHaveBeenCalledTimes(2);
  const [value, files] = vi.mocked(api.uploadCase).mock.calls[1];
  expect(value.post.images.map((image) => image.role)).toEqual(["image"]);
  expect(files).toHaveLength(1);
  expect(files[0].file.name).toBe("after.png");
});
