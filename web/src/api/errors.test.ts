import { describe, expect, it } from "vitest";
import { ApiClientError } from "./client";
import { describeError } from "./errors";

describe("errors use readable explanations and retain diagnostic codes", () => {
  it("explains a model runner failure without exposing exit-code jargon", () => {
    const value = describeError(new ApiClientError("XMODAL_RUNNER_FAILED", "model runner exited with code 1", 503));
    expect(value.code).toBe("XMODAL_RUNNER_FAILED");
    expect(value.message).toContain("图片与文字的联合核验未能完成");
    expect(value.message).not.toContain("code 1");
  });
  it("gives an honest action for an exhausted session", () => {
    expect(describeError(new ApiClientError("CANDIDATE_REQUEST_BUDGET_EXHAUSTED", "budget", 503)).message).toContain("次数已用完");
  });
  it("preserves an unfamiliar business error instead of inventing its cause", () => {
    expect(describeError(new ApiClientError("CUSTOM", "原始业务说明", 400))).toEqual({ code: "CUSTOM", message: "原始业务说明" });
  });
});
