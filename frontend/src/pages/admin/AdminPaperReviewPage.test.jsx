import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  bulkVerifyMarkSchemes,
  bulkVerifyQuestions,
  getAdminPaper,
  getAnswerSuggestions,
  importMarkSchemes,
  listPaperQuestions,
  publishPaper,
  rejectQuestion,
  saveMarkScheme,
  updateQuestion,
} from "../../services/api";
import { setAdminToken } from "../../services/adminToken";
import { renderApp } from "../../test/renderApp";

vi.mock("../../services/api", () => ({
  getAdminPaper: vi.fn(),
  listPaperQuestions: vi.fn(),
  updateQuestion: vi.fn(),
  addQuestion: vi.fn(),
  verifyQuestion: vi.fn(),
  rejectQuestion: vi.fn(),
  restoreQuestion: vi.fn(),
  bulkVerifyQuestions: vi.fn(),
  importMarkSchemes: vi.fn(),
  getAnswerSuggestions: vi.fn(),
  saveMarkScheme: vi.fn(),
  verifyMarkScheme: vi.fn(),
  bulkVerifyMarkSchemes: vi.fn(),
  publishPaper: vi.fn(),
  fetchAdminFileUrl: vi.fn(() => Promise.resolve("blob:image")),
  getAdminErrorMessage: vi.fn((error) => error?.message || "Something went wrong."),
  getErrorMessage: vi.fn(() => "Something went wrong."),
  getPublishBlockers: vi.fn((error) => error?.blockers || []),
}));

const BLOCKERS = [
  "Question 2 is not verified.",
  "Question 2 has no mark scheme.",
  "Question 3 has no mark scheme.",
];

const PAPER = {
  paper_id: "paper-1",
  title: "2025 KS2 Maths Paper 1",
  subject: "Maths",
  year: 2025,
  paper_number: 1,
  verification_status: "pending_review",
  created_at: "2026-12-01T10:00:00Z",
  question_count: 4,
  questions_by_status: { pending_review: 2, verified: 1, rejected: 1, published: 0 },
  mark_schemes_verified: 1,
  can_publish: false,
  blocker_count: BLOCKERS.length,
  source_name: "Standards and Testing Agency",
  source_url: null,
  licence: "Open Government Licence v3.0",
  attribution: null,
  page_count: 5,
  blockers: BLOCKERS,
};

function makeQuestion(number, overrides = {}) {
  return {
    id: `q${number}`,
    paper_id: "paper-1",
    question_number: String(number),
    question_text: "456 - 385 =",
    extracted_text: "456 - 385 =",
    question_type: null,
    marks: 1,
    page_number: 2,
    order_index: number,
    show_your_method: false,
    bbox: [0, 0, 100, 100],
    extraction_confidence: "high",
    extraction_warnings: [],
    verification_status: "pending_review",
    verified_at: null,
    published_at: null,
    mark_scheme: null,
    ...overrides,
  };
}

const QUESTIONS = [
  makeQuestion(1, {
    verification_status: "verified",
    mark_scheme: { id: "m1", accepted_answers: ["71"], marking_guidance: [], verification_status: "verified", verified_at: null },
  }),
  makeQuestion(2, { question_text: "6 [?] 832 =", extraction_confidence: "low", page_number: 3 }),
  makeQuestion(3, {
    question_text: "904 - 8 =",
    mark_scheme: { id: "m3", accepted_answers: ["896"], marking_guidance: ["Accept 896.0"], verification_status: "pending_review", verified_at: null },
  }),
  makeQuestion(4, { question_text: "Turn over", verification_status: "rejected" }),
];

const SUGGESTIONS = [
  { question_id: "q1", question_number: "1", accepted_answers: ["71"], reason: null, saved_key_accepts_calculated: true },
  {
    question_id: "q2",
    question_number: "2",
    accepted_answers: [],
    reason: "Replace the [?] in the question first.",
    saved_key_accepts_calculated: null,
  },
  { question_id: "q3", question_number: "3", accepted_answers: ["896"], reason: null, saved_key_accepts_calculated: true },
];

function loadPaper(paper = PAPER, questions = QUESTIONS) {
  getAdminPaper.mockResolvedValue(paper);
  listPaperQuestions.mockResolvedValue(questions);
}

async function openReview() {
  renderApp("/admin/papers/paper-1");
  await screen.findByRole("heading", { name: "2025 KS2 Maths Paper 1" });
  return userEvent.setup();
}

function questionRow(number) {
  return screen.getByText(`Question ${number}`, { selector: "strong" }).closest("li");
}

describe("AdminPaperReviewPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    sessionStorage.clear();
    setAdminToken("the-admin-token");
    loadPaper();
    getAnswerSuggestions.mockResolvedValue(SUGGESTIONS);
  });

  it("shows the paper, its progress and the original PDF", async () => {
    await openReview();

    expect(screen.getByText(/Maths · 2025 · Paper 1 · 5 pages/)).toBeInTheDocument();
    // 3 questions count (one is rejected); 1 verified, 2 answer keys entered, 1 verified.
    expect(screen.getByRole("progressbar", { name: "Questions verified" })).toHaveAttribute("aria-valuenow", "1");
    expect(screen.getByRole("progressbar", { name: "Questions verified" })).toHaveAttribute("aria-valuemax", "3");
    expect(screen.getByRole("progressbar", { name: "Answer keys entered" })).toHaveAttribute("aria-valuenow", "2");
    expect(screen.getByText("Page 1 of 5")).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: "Page 1 of the original PDF" })).toHaveAttribute("src", "blob:image");
  });

  it("shows each question's state and what blocks it", async () => {
    await openReview();

    expect(within(questionRow(1)).getByText("Verified")).toBeInTheDocument();
    expect(within(questionRow(2)).getByText("Blocked")).toBeInTheDocument();
    expect(within(questionRow(2)).getByText(/Replace every \[\?\]/)).toBeInTheDocument();
    expect(within(questionRow(2)).getByText("Low confidence")).toBeInTheDocument();
    expect(within(questionRow(3)).getByText("Pending review")).toBeInTheDocument();
    expect(within(questionRow(4)).getByText("Rejected")).toBeInTheDocument();
    expect(within(questionRow(4)).getByRole("button", { name: "Restore Question 4" })).toBeInTheDocument();
  });

  it("only lets pending questions be selected", async () => {
    await openReview();

    expect(screen.queryByRole("checkbox", { name: "Select Question 1" })).not.toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Select Question 2" })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Select Question 3" })).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "Select Question 4" })).not.toBeInTheDocument();
  });

  it("bulk verifies only the selected questions, after confirming, and shows skipped ones", async () => {
    bulkVerifyQuestions.mockResolvedValue({
      paper_id: "paper-1",
      verified: 1,
      already_verified: 0,
      skipped: 1,
      results: [
        { question_id: "q2", question_number: "2", result: "skipped", reason: "Replace every [?] with the symbol shown in the original PDF before verifying." },
        { question_id: "q3", question_number: "3", result: "verified", reason: null },
      ],
    });
    const user = await openReview();

    await user.click(screen.getByRole("checkbox", { name: "Select Question 2" }));
    await user.click(screen.getByRole("checkbox", { name: "Select Question 3" }));
    expect(screen.getByText("2 selected")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Verify selected questions" }));

    // Nothing is sent before the administrator confirms.
    const dialog = screen.getByRole("dialog", { name: "Verify 2 questions?" });
    expect(within(dialog).getByText(/1 selected question still has problems and will be skipped/)).toBeInTheDocument();
    expect(bulkVerifyQuestions).not.toHaveBeenCalled();

    await user.click(within(dialog).getByRole("button", { name: "Verify" }));

    expect(bulkVerifyQuestions).toHaveBeenCalledWith("paper-1", ["q2", "q3"]);
    const result = await screen.findByRole("status", { name: "Questions verified" });
    expect(result).toHaveTextContent("1 verified · 1 skipped");
    expect(result).toHaveTextContent("Question 2: Replace every [?]");
    expect(listPaperQuestions).toHaveBeenCalledTimes(2); // loaded again after the change
  });

  it("cancelling the confirmation verifies nothing", async () => {
    const user = await openReview();

    await user.click(screen.getByRole("checkbox", { name: "Select Question 3" }));
    await user.click(screen.getByRole("button", { name: "Verify selected questions" }));
    await user.click(screen.getByRole("button", { name: "Cancel" }));

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(bulkVerifyQuestions).not.toHaveBeenCalled();
  });

  it("select all only selects the pending questions shown", async () => {
    const user = await openReview();

    await user.click(screen.getByRole("button", { name: "Select all shown (2)" }));

    expect(screen.getByText("2 selected")).toBeInTheDocument();
  });

  it("opens a question beside its PDF page and saves corrections", async () => {
    updateQuestion.mockResolvedValue({});
    const user = await openReview();

    await user.click(screen.getByRole("button", { name: "Review Question 2" }));

    expect(screen.getByText("Page 3 of 5")).toBeInTheDocument();
    expect(await screen.findByRole("img", { name: "Question 2 in the original PDF" })).toBeInTheDocument();

    const text = within(questionRow(2)).getByLabelText("Question text");
    await user.clear(text);
    await user.type(text, "6 × 832 =");
    const number = within(questionRow(2)).getByLabelText("Number");
    await user.clear(number);
    await user.type(number, "2a");
    await user.click(within(questionRow(2)).getByRole("button", { name: "Save changes" }));

    expect(updateQuestion).toHaveBeenCalledWith("q2", { question_number: "2a", question_text: "6 × 832 =" });
    expect(await screen.findByText("Question 2 saved.")).toBeInTheDocument();
  });

  it("warns that editing a verified question sends it back to review", async () => {
    const user = await openReview();

    await user.click(screen.getByRole("button", { name: "Review Question 1" }));
    const marks = within(questionRow(1)).getByLabelText("Marks");
    await user.clear(marks);
    await user.type(marks, "2");

    expect(within(questionRow(1)).getByText(/sends this question back to pending review/)).toBeInTheDocument();
  });

  it("rejects a question and shows the backend's error when a change fails", async () => {
    rejectQuestion.mockRejectedValueOnce(new Error("Question not found."));
    const user = await openReview();

    await user.click(screen.getByRole("button", { name: "Reject Question 3" }));

    expect(rejectQuestion).toHaveBeenCalledWith("q3");
    expect(await screen.findByRole("alert")).toHaveTextContent("Question not found.");
  });

  it("filters the questions", async () => {
    const user = await openReview();

    await user.click(screen.getByRole("button", { name: "Blocked (1)" }));

    expect(screen.getByText("Question 2", { selector: "strong" })).toBeInTheDocument();
    expect(screen.queryByText("Question 3", { selector: "strong" })).not.toBeInTheDocument();
  });

  describe("mark schemes", () => {
    it("imports answer keys from the official mark scheme after confirming", async () => {
      importMarkSchemes.mockResolvedValue({ mark_schemes_imported: 2 });
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      await user.click(screen.getByText("Paste answer keys as text instead"));
      await user.type(screen.getByLabelText("Answer keys"), "2: 4992\n3: 896; 896.0 | Accept 896.0");
      await user.click(screen.getByRole("button", { name: "Import 2 answer keys" }));
      const dialog = screen.getByRole("dialog", { name: "Import 2 answer keys?" });
      expect(within(dialog).getByText(/replaces the existing answer key for question 3/)).toBeInTheDocument();
      await user.click(within(dialog).getByRole("button", { name: "Import" }));

      expect(importMarkSchemes).toHaveBeenCalledWith("paper-1", [
        { question_number: "2", accepted_answers: ["4992"], marking_guidance: [] },
        { question_number: "3", accepted_answers: ["896", "896.0"], marking_guidance: ["Accept 896.0"] },
      ]);
    });

    it("refuses to import lines for unknown or rejected questions", async () => {
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      await user.click(screen.getByText("Paste answer keys as text instead"));
      await user.type(screen.getByLabelText("Answer keys"), "4: 7\n9: 5");

      expect(screen.getByText("Not in this paper: question 9.")).toBeInTheDocument();
      expect(screen.getByText(/Rejected: question 4/)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Import 2 answer keys" })).toBeDisabled();
    });

    it("lists the answer keys of questions that are not rejected", async () => {
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      expect(within(questionRow(1)).getByText("Verified")).toBeInTheDocument();
      expect(within(questionRow(2)).getByText("No answer key")).toBeInTheDocument();
      expect(within(questionRow(3)).getByText("896")).toBeInTheDocument();
      expect(within(questionRow(3)).getByText("Accept 896.0")).toBeInTheDocument();
      expect(screen.queryByText("Question 4", { selector: "strong" })).not.toBeInTheDocument();
      // Only the answer key waiting for review can be selected.
      expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    });

    it("edits an answer key", async () => {
      saveMarkScheme.mockResolvedValue({});
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      await user.click(screen.getByRole("button", { name: "Edit answer key for Question 1" }));
      expect(within(questionRow(1)).getByText(/sends this answer key back to pending review/)).toBeInTheDocument();
      const answers = within(questionRow(1)).getByLabelText(/Accepted answers/);
      await user.type(answers, "\nseventy-one");
      await user.click(within(questionRow(1)).getByRole("button", { name: "Save answer key" }));

      expect(saveMarkScheme).toHaveBeenCalledWith("q1", ["71", "seventy-one"], []);
    });

    it("pre-fills empty answer keys with calculated answers, without saving them", async () => {
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      // Saved keys keep their own answers; question 2 cannot be calculated yet.
      expect(await screen.findByLabelText("Accepted answers for Question 1")).toHaveValue("71");
      expect(screen.getByLabelText("Accepted answers for Question 3")).toHaveValue("896");
      expect(screen.getByLabelText("Accepted answers for Question 2")).toHaveValue("");
      expect(screen.getByText(/Not calculated: Replace the \[\?\]/)).toBeInTheDocument();
      expect(screen.queryByLabelText("Accepted answers for Question 4")).not.toBeInTheDocument(); // rejected
      expect(screen.getByRole("button", { name: "Nothing to save" })).toBeDisabled();
      expect(importMarkSchemes).not.toHaveBeenCalled();
    });

    it("saves typed and calculated answer keys together, after confirming", async () => {
      loadPaper(PAPER, QUESTIONS.map((q) => (q.id === "q3" ? { ...q, mark_scheme: null } : q)));
      importMarkSchemes.mockResolvedValue({ mark_schemes_imported: 2 });
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      // Question 3 has no saved key, so its calculated answer is pre-filled.
      expect(await screen.findByLabelText("Accepted answers for Question 3")).toHaveValue("896");
      await user.type(screen.getByLabelText("Accepted answers for Question 2"), "4992");
      await user.click(screen.getByRole("button", { name: "Save 2 answer keys" }));

      const dialog = screen.getByRole("dialog", { name: "Save 2 answer keys?" });
      expect(within(dialog).getByText(/1 answer was calculated, not taken from the official mark scheme/)).toBeInTheDocument();
      expect(importMarkSchemes).not.toHaveBeenCalled();
      await user.click(within(dialog).getByRole("button", { name: "Save" }));

      expect(importMarkSchemes).toHaveBeenCalledWith("paper-1", [
        { question_number: "2", accepted_answers: ["4992"], marking_guidance: [] },
        { question_number: "3", accepted_answers: ["896"], marking_guidance: [] },
      ]);
    });

    it("warns before replacing a verified answer key from the grid", async () => {
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      await user.type(await screen.findByLabelText("Accepted answers for Question 1"), "; seventy-one");
      await user.click(screen.getByRole("button", { name: "Save 1 answer key" }));

      expect(within(screen.getByRole("dialog")).getByText(/replaces 1 saved answer key, including 1 verified/)).toBeInTheDocument();
    });

    it("flags a saved answer key that does not accept the calculated answer", async () => {
      getAnswerSuggestions.mockResolvedValue([
        { ...SUGGESTIONS[0], accepted_answers: ["72"], saved_key_accepts_calculated: false },
        ...SUGGESTIONS.slice(1),
      ]);
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      expect(await screen.findByText(/Saved key does not accept the calculated answer/)).toHaveTextContent("72");
    });

    it("bulk verifies only the selected answer keys", async () => {
      bulkVerifyMarkSchemes.mockResolvedValue({
        paper_id: "paper-1",
        verified: 1,
        already_verified: 0,
        skipped: 0,
        results: [{ question_id: "q3", question_number: "3", result: "verified", reason: null }],
      });
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: "Mark schemes" }));

      await user.click(screen.getByRole("checkbox", { name: "Select answer key for Question 3" }));
      await user.click(screen.getByRole("button", { name: "Verify selected answer keys" }));
      await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Verify" }));

      expect(bulkVerifyMarkSchemes).toHaveBeenCalledWith("paper-1", ["q3"]);
      expect(await screen.findByRole("status", { name: "Answer keys verified" })).toHaveTextContent("1 verified");
    });
  });

  describe("publishing", () => {
    it("shows the checklist and blockers, and cannot publish yet", async () => {
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: /Publish/ }));

      expect(screen.getByText(/Every question is verified or rejected \(1 \/ 3 verified\)/)).toBeInTheDocument();
      expect(screen.getByText(/Every answer key is verified \(1 \/ 3\)/)).toBeInTheDocument();
      for (const blocker of BLOCKERS) {
        expect(screen.getByText(blocker)).toBeInTheDocument();
      }
      expect(screen.getByRole("button", { name: "Publish paper" })).toBeDisabled();
    });

    it("publishes after confirming when nothing blocks it", async () => {
      loadPaper({ ...PAPER, can_publish: true, blockers: [], blocker_count: 0 });
      publishPaper.mockResolvedValue({ paper_id: "paper-1", verification_status: "published", questions_published: 3 });
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: /Publish/ }));

      await user.click(screen.getByRole("button", { name: "Publish paper" }));
      expect(publishPaper).not.toHaveBeenCalled();
      await user.click(within(screen.getByRole("dialog", { name: "Publish this paper?" })).getByRole("button", { name: "Publish" }));

      expect(publishPaper).toHaveBeenCalledWith("paper-1");
      expect(await screen.findByText(/3 questions are ready for practice/)).toBeInTheDocument();
    });

    it("shows the backend's blockers if it refuses to publish", async () => {
      loadPaper({ ...PAPER, can_publish: true, blockers: [], blocker_count: 0 });
      publishPaper.mockRejectedValue(
        Object.assign(new Error("The paper cannot be published yet."), { blockers: ["Question 3 mark scheme is not verified."] })
      );
      const user = await openReview();
      await user.click(screen.getByRole("tab", { name: /Publish/ }));

      await user.click(screen.getByRole("button", { name: "Publish paper" }));
      await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Publish" }));

      const alert = await screen.findByRole("alert");
      expect(alert).toHaveTextContent("The paper cannot be published yet.");
      expect(alert).toHaveTextContent("Question 3 mark scheme is not verified.");
    });
  });
});
