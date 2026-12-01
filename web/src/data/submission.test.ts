import { afterEach, describe, expect, it, vi } from "vitest";
import { buildUploadCase, getSubmission, parseCommentCsv, parseCommentTime, parsePastedComments, rememberSubmission, validateImage } from "./submission";

afterEach(() => { vi.unstubAllGlobals(); sessionStorage.clear(); });

describe("user material contracts", () => {
  it("keeps missing comment metadata unknown rather than inventing time or identity", () => {
    expect(parsePastedComments(" 很好用\n\n一样的评论\r\n一样的评论 ")).toEqual([
      { text: "很好用", timestamp: null, rating: null, account: null },
      { text: "一样的评论", timestamp: null, rating: null, account: null },
      { text: "一样的评论", timestamp: null, rating: null, account: null },
    ]);
    expect(() => parsePastedComments(Array(201).fill("评论").join("\n"))).toThrow(/最多提交/);
  });
  it("parses quoted UTF-8 CSV comments and preserves record metadata", () => {
    expect(parseCommentCsv('\uFEFFtext,timestamp,rating,account\r\n"好用,但需要\n再观察",2026-10-13 10:30,4,user-1\r\n"他说""有效""",,,\r\n')).toEqual([
      { text: "好用,但需要\n再观察", timestamp: "2026-10-13T02:30:00.000Z", rating: 4, account: "user-1" },
      { text: '他说"有效"', timestamp: null, rating: null, account: null },
    ]);
  });
  it("rejects malformed CSV fields, impossible times and invalid ratings", () => {
    expect(() => parseCommentCsv('text,rating\n好用,6')).toThrow(/评分/);
    expect(() => parseCommentCsv('text,timestamp\n好用,2026-02-30 10:30')).toThrow(/日期/);
    expect(() => parseCommentCsv('text,text\na,b')).toThrow(/不能重复/);
    expect(() => parseCommentCsv('text,__proto__\na,b')).toThrow(/可用列/);
    expect(() => parseCommentCsv('text\n"未结束')).toThrow(/未闭合/);
    expect(parseCommentTime("2026-10-13T10:30:00+08:00")).toBe("2026-10-13T02:30:00.000Z");
    expect(parseCommentTime("")).toBeNull();
  });
  it("constructs a user Case with system filenames and hashed original file bytes", async () => {
    const digest = vi.fn<(algorithm: string, bytes: ArrayBuffer) => Promise<ArrayBuffer>>().mockResolvedValue(new Uint8Array(32).fill(0xab).buffer);
    vi.stubGlobal("crypto", { subtle: { digest } });
    const before = new File([new Uint8Array([1, 2, 3])], "../before.PNG", { type: "image/png" });
    const after = new File([new Uint8Array([4, 5, 6])], "after.jpeg", { type: "image/jpeg" });
    const result = await buildUploadCase({ before, after, additional: [], content: "  连续使用7天，细纹消失。  ", platform: "平台", product: "", comments: [{ text: "很好用", timestamp: null, rating: null, account: "person" }] }, "user_001");
    expect(result.caseData.post.content).toBe("连续使用7天，细纹消失。");
    expect(result.caseData.source_type).toBe("user_upload");
    expect(result.files.map((item) => item.name)).toEqual(["before.png", "after.jpg"]);
    expect(result.files[0].file).toBe(before);
    expect(result.caseData.post.images.map((item) => item.role)).toEqual(["before", "after"]);
    expect(result.caseData.post.images[0].sha256).toBe("ab".repeat(32));
    expect(new Uint8Array(digest.mock.calls[0][1] as ArrayBuffer)).toEqual(new Uint8Array([1, 2, 3]));
    expect(result.caseData.comments[0].account_id_hash).toBe(`sha256:${"ab".repeat(32)}`);
    expect(JSON.stringify(result.caseData)).not.toContain("person");
  });
  it("submits a single original without inventing a before/after pair", async () => {
    const digest = vi.fn().mockResolvedValue(new Uint8Array(32).fill(0xcd).buffer);
    vi.stubGlobal("crypto", { subtle: { digest } });
    const image = new File([new Uint8Array([7, 8, 9])], "original.png", { type: "image/png" });
    const result = await buildUploadCase({ mode: "single", before: null, after: image, additional: [], content: "宣称原文", platform: "", product: "", comments: [] }, "single_001");
    expect(result.files).toEqual([{ file: image, name: "image.png" }]);
    expect(result.caseData.post.images).toEqual([{ image_id: "img_01", path: "image.png", role: "image", sha256: "cd".repeat(32) }]);
    expect(new Uint8Array(digest.mock.calls[0][1])).toEqual(new Uint8Array([7, 8, 9]));
  });
  it("checks image types and refuses oversized or empty files before uploading", () => {
    expect(() => validateImage(new File(["x"], "image.heic"))).toThrow(/HEIC/);
    expect(() => validateImage(new File([], "image.png"))).toThrow(/为空/);
    const huge = new File(["x"], "image.png");
    Object.defineProperty(huge, "size", { value: 51 * 1024 * 1024 });
    expect(() => validateImage(huge)).toThrow(/50 MB/);
  });
  it("keeps reading concerns separate and binds them to the matching run and Case", () => {
    rememberSubmission({ version: 1, runId: "run_1", caseId: "user_1", focus: "comment", note: "我关心评论重复" });
    expect(getSubmission("run_1", "user_1")?.note).toBe("我关心评论重复");
    expect(getSubmission("run_1", "other_case")).toBeNull();
    sessionStorage.setItem("trustlens:submission:run_1", "broken json");
    expect(getSubmission("run_1", "user_1")).toBeNull();
  });
});
