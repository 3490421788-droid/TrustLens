import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { Evidence } from "../api/types";
import { rememberSubmission } from "../data/submission";
import { SubmissionReadingNote } from "./SubmissionReadingNote";

afterEach(() => sessionStorage.clear());
it("selects actual evidence related to the reading focus", async () => {
  rememberSubmission({ version: 1, runId: "run", caseId: "case", focus: "comment", note: "我关心评论" });
  const onSelect = vi.fn();
  render(<SubmissionReadingNote runId="run" caseId="case" evidence={[{ evidence_id: "review_1", dimension: "review_forensics" } as Evidence]} onSelect={onSelect} />);
  await userEvent.click(screen.getByRole("link", { name: /查看相关证据/ }));
  expect(onSelect).toHaveBeenCalledWith("review_1");
  expect(screen.getByText("我关心评论")).toBeInTheDocument();
});
it("states missing evidence instead of inventing an answer", () => {
  rememberSubmission({ version: 1, runId: "run", caseId: "case", focus: "comment", note: "评论真实吗？" });
  render(<SubmissionReadingNote runId="run" caseId="case" evidence={[]} onSelect={vi.fn()} />);
  expect(screen.getByText(/没有产生该方向/)).toBeInTheDocument();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});
it("does not show concerns belonging to another Case", () => {
  rememberSubmission({ version: 1, runId: "run", caseId: "case", focus: "all", note: "只属于这个案例" });
  const { container } = render(<SubmissionReadingNote runId="run" caseId="other" evidence={[]} onSelect={vi.fn()} />);
  expect(container).toBeEmptyDOMElement();
});
