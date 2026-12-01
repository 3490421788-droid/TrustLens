import { describe, expect, it } from "vitest";
import type { DimensionResult, Evidence, Report, Run } from "../api/types";
import { caveatsForReader, dimensionForReader, findingForReader, meaningForReader, nextStepForReader } from "./reportPresentation";

const ocr = {
  evidence_id: "ocr_1", dimension: "content_parsing",
  finding: "PP-OCRv6 提取 3 个文本框，其中 1 个低置信度文本待人工校正",
  producer: { method: "ppocr_v6_adapter_v1", role: "traceable_text_extraction" },
  relation: { status: "insufficient" },
} as Evidence;
const dimension: DimensionResult = { dimension: "claim_verification", status: "insufficient", evidence_ids: ["ocr_1"], risk_score: 0, summary: ocr.finding, limitations: [] };

describe("report reading preserves evidence boundaries", () => {
  it("explains uncertain image text without claiming that the promotion is verified", () => {
    const snapshot = JSON.stringify(ocr);
    expect(findingForReader(ocr)).toBe("从图片中读到 3 段文字。其中 1 段识别不确定，需要进一步核对。");
    const view = dimensionForReader(dimension, [ocr], null);
    expect(view.status).toBe("还缺宣传依据");
    expect(view.meaning).toContain("还不能确认");
    expect(caveatsForReader(ocr)[0]).toContain("不代表");
    expect(JSON.stringify(ocr)).toBe(snapshot);
  });
  it("does not interpret an insufficient zero score as low risk", () => {
    const report = { overall: { verdict: "insufficient", risk_score: 0 } } as Report;
    const text = meaningForReader(report);
    expect(text.title).toBe("先核对依据，再作判断");
    expect(text.description).toContain("还不足以确认");
    expect(JSON.stringify(text)).not.toContain("低风险");
    expect(report.overall.risk_score).toBe(0);
  });
  it("distinguishes a valid single-image skip from a failed image check", () => {
    const image: DimensionResult = { ...dimension, dimension: "image_forensics", status: "unavailable", evidence_ids: [], risk_score: null };
    const skipped = { modules: [{ status: "skipped", failure_code: "FACE_PAIR_NOT_APPLICABLE" }] } as Run;
    expect(dimensionForReader(image, [], skipped).status).toBe("单图未做前后对比");
    const failed = { modules: [{ status: "failed", failure_code: "MEDIAPIPE_RUNNER_FAILED" }] } as Run;
    expect(dimensionForReader(image, [], failed).status).toBe("本项暂未得出结果");
    expect(dimensionForReader(image, [], failed).meaning).toContain("不能");
  });
  it("labels absent comments only when the report explicitly says none were supplied", () => {
    const comments: DimensionResult = { ...dimension, dimension: "review_forensics", status: "unavailable", summary: "案例未提供评论，未执行评论真实性分析", evidence_ids: [] };
    expect(dimensionForReader(comments, [], null).status).toBe("未提供评论");
    expect(dimensionForReader({ ...comments, summary: "评论执行器失败" }, [], null).status).toBe("本项暂未得出结果");
  });
  it("explains face comparison and a face count failure without calling either image real", () => {
    const face = { ...ocr, dimension: "image_forensics", finding: "before/after 人脸相似变换对齐后的关键点归一化中位残差为 0.001234", producer: { method: "mediapipe_alignment_v1", role: "geometry_alignment_baseline" } } as Evidence;
    const snapshot = JSON.stringify(face);
    const paired: DimensionResult = { ...dimension, dimension: "image_forensics", status: "completed" };
    const result = dimensionForReader(paired, [face], null);
    expect(result.status).toBe("已比较前后人脸");
    expect(result.summary).not.toContain("0.001234");
    expect(result.meaning).toContain("不能单独确认");
    const failed = { modules: [{ status: "failed", failure_code: "FACE_COUNT_UNSUPPORTED" }] } as Run;
    const unavailable = dimensionForReader({ ...paired, status: "unavailable" }, [], failed);
    expect(unavailable.summary).toContain("每张图片");
    expect(unavailable.meaning).toContain("没有得出图片真假的结论");
    expect(JSON.stringify(face)).toBe(snapshot);
  });
  it("does not turn an unknown image-text relation into agreement", () => {
    const cross = { ...ocr, dimension: "cross_modal", relation: { status: "unknown", claim_ids: [] } } as Evidence;
    const view = dimensionForReader({ ...dimension, dimension: "cross_modal", status: "completed" }, [cross], null);
    expect(view.meaning).toContain("还不能确认");
    expect(view.meaning).not.toContain("能够对应");
    const supported = dimensionForReader({ ...dimension, dimension: "cross_modal", status: "completed" }, [{ ...cross, relation: { status: "supports", claim_ids: [] } }], null);
    expect(supported.meaning).toContain("不等于功效");
  });
  it("keeps unfamiliar producer findings intact and clarifies optional missing material", () => {
    const other = { ...ocr, dimension: "image_generation", finding: "一条尚未归类的原始发现" } as Evidence;
    expect(findingForReader(other)).toBe(other.finding);
    expect(nextStepForReader("评论输入")).toContain("需要核验评论时再补充");
    expect(nextStepForReader("未映射的原始材料说明")).toBe("未映射的原始材料说明");
  });
});
