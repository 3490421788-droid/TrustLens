import { describe, expect, it } from "vitest";
import { commentHighlightIds, highlightedText } from "./evidencePresentation";

describe("evidence presentation boundaries", () => {
  it("uses Python character offsets even when the original contains emoji", () => {
    expect(highlightedText("💄连续7天", { start: 1, end: 5 })).toEqual({ before: "💄", selected: "连续7天", after: "" });
    expect(highlightedText("原文", { start: 0, end: 4 })).toBeNull();
    expect(highlightedText("原文", { start: -1, end: 1 })).toBeNull();
  });

  it("never turns a topic cluster or review scope into anomalous comments", () => {
    const scope: Parameters<typeof commentHighlightIds>[0] = { localization: { comment_ids: ["c1", "c2"], transform_chain: [{ operation: "custom", name: "review_signal_presentation", parameters: { scope: "review_scope_only", highlight_comment_ids: ["c1"] } }] } };
    expect(commentHighlightIds(scope)).toEqual([]);
    const signals: Parameters<typeof commentHighlightIds>[0] = { ...scope, localization: { ...scope.localization, transform_chain: [{ operation: "custom", name: "review_signal_presentation", parameters: { scope: "candidate_signals", highlight_comment_ids: ["c1", "unknown"] } }] } };
    expect(commentHighlightIds(signals)).toEqual(["c1"]);
  });
});
