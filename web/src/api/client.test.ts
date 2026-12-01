import { describe, expect, it, vi } from "vitest";

import { ApiClientError, createCase, getReplay, getRun, replayArtifactUrl, uploadCase } from "./client";
import type { Case, Run } from "./types";

const testCase = { case_id: "case_1" } as Case;

describe("API client", () => {
  it("uploads original files and Case metadata using the browser multipart boundary", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(testCase), { status: 201 }));
    const file = new File(["original bytes"], "user-name.png", { type: "image/png" });
    await uploadCase(testCase, [{ file, name: "before.png" }]);
    const [path, request] = vi.mocked(fetch).mock.calls[0];
    expect(path).toBe("/api/cases/upload");
    expect(request?.headers).toBeUndefined();
    const form = request?.body as FormData;
    expect(form.get("case_json")).toBe(JSON.stringify(testCase));
    expect((form.get("files") as File).name).toBe("before.png");
  });
  it("sends the generated Case contract as JSON", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(testCase), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await createCase(testCase);

    expect(fetch).toHaveBeenCalledWith("/api/cases", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(testCase),
    });
  });

  it("preserves stable business error codes", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: { code: "RUN_NOT_FOUND", message: "run missing" },
        }),
        { status: 404, headers: { "Content-Type": "application/json" } },
      ),
    );

    await expect(getRun("missing")).rejects.toMatchObject({
      name: "ApiClientError",
      code: "RUN_NOT_FOUND",
      status: 404,
      message: "run missing",
    } satisfies Partial<ApiClientError>);
  });

  it("turns FastAPI validation details into a readable message", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          detail: [{ loc: ["body", "case_id"], msg: "Field required" }],
        }),
        { status: 422, headers: { "Content-Type": "application/json" } },
      ),
    );

    await expect(createCase(testCase)).rejects.toMatchObject({
      code: "VALIDATION_ERROR",
      message: "case_id: Field required",
    });
  });

  it("rejects malformed success payloads instead of hiding the contract issue", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response("not-json", { status: 200 }),
    );

    await expect(getRun("run_1")).rejects.toMatchObject({
      code: "INVALID_RESPONSE",
    });
  });

  it("returns a run from the expected endpoint", async () => {
    const run = { run_id: "run_1", status: "completed" } as Run;
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(run), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await expect(getRun("run_1")).resolves.toEqual(run);
    expect(fetch).toHaveBeenCalledWith("/api/runs/run_1", undefined);
  });

  it("encodes replay and artifact identifiers", async () => {
    const payload = { label: "预跑真实快照，不是现场推理" };
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify(payload), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );

    await expect(getReplay("run/001")).resolves.toEqual(payload);
    expect(fetch).toHaveBeenCalledWith("/api/replays/run%2F001", undefined);
    expect(replayArtifactUrl("run/001", "ev 1", "raw/1")).toBe(
      "/api/replays/run%2F001/artifacts/ev%201/raw%2F1",
    );
  });
});
