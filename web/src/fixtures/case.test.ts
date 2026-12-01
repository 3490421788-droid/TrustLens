import { describe, expect, it } from "vitest";

import { buildFixtureCase, OFFLINE_PRESETS } from "./case";

describe("fixture Case", () => {
  it("builds a contract-shaped synthetic case with a fresh id", () => {
    const first = buildFixtureCase("alpha");
    const second = buildFixtureCase("beta");

    expect(first.schema_version).toBe("1.0");
    expect(first.case_id).toBe("fixture_alpha");
    expect(second.case_id).toBe("fixture_beta");
    expect(first.post.images).toHaveLength(2);
    expect(
      first.post.images.every((image) => /^[a-f0-9]{64}$/.test(image.sha256)),
    ).toBe(true);
    expect(first.post.images.map((image) => image.sha256)).toEqual([
      "0914cdd118ae67816d0ba501913368618a046b5351508be14cf97adb1418d6c3",
      "ff11b9ae7a2f368fbcf27fd8e1d529a689a32e167bf66506dbd8266e5884ee8b",
    ]);
    expect(first.metadata.platform).toBe("synthetic");
  });

  it("keeps four distinct synthetic offline presets", () => {
    expect(OFFLINE_PRESETS).toHaveLength(4);
    expect(new Set(OFFLINE_PRESETS.map((preset) => preset.caseId)).size).toBe(4);
    expect(OFFLINE_PRESETS.map((preset) => preset.caseId)).toEqual([
      "case_smoke_001",
      "case_smoke_004",
      "case_smoke_012",
      "case_smoke_011",
    ]);
  });
});
