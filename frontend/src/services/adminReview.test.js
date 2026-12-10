import { describe, expect, it } from "vitest";
import {
  markSchemeState,
  parseMarkSchemeText,
  questionProblems,
  questionState,
  reviewCounts,
  summariseBulkResult,
} from "./adminReview";

const question = (overrides = {}) => ({
  id: "q",
  question_number: "1",
  question_text: "456 - 385 =",
  marks: 1,
  order_index: 1,
  verification_status: "pending_review",
  mark_scheme: null,
  ...overrides,
});

describe("question states", () => {
  it("marks questions with [?] or no marks as blocked", () => {
    expect(questionState(question())).toBe("pending");
    expect(questionState(question({ question_text: "6 [?] 832 =" }))).toBe("blocked");
    expect(questionState(question({ marks: null }))).toBe("blocked");
    expect(questionProblems(question({ question_text: "6 [?] 832 =", marks: null }))).toEqual([
      "Replace every [?] with the symbol shown in the PDF.",
      "Enter the marks.",
    ]);
  });

  it("keeps the backend's status for checked questions", () => {
    expect(questionState(question({ verification_status: "verified" }))).toBe("verified");
    expect(questionState(question({ verification_status: "rejected", marks: null }))).toBe("rejected");
  });

  it("describes answer keys", () => {
    expect(markSchemeState(question())).toBe("missing");
    expect(markSchemeState(question({ mark_scheme: { verification_status: "pending_review" } }))).toBe("pending");
    expect(markSchemeState(question({ mark_scheme: { verification_status: "verified" } }))).toBe("verified");
  });
});

describe("reviewCounts", () => {
  it("counts only questions that are not rejected", () => {
    const counts = reviewCounts([
      question({ verification_status: "verified", mark_scheme: { verification_status: "verified" } }),
      question({ verification_status: "published", mark_scheme: { verification_status: "verified" } }),
      question({ marks: null, mark_scheme: { verification_status: "pending_review" } }),
      question({ verification_status: "rejected", mark_scheme: { verification_status: "verified" } }),
    ]);

    expect(counts).toEqual({
      total: 4,
      required: 3,
      rejected: 1,
      questionsVerified: 2,
      blocked: 1,
      answerKeysEntered: 3,
      answerKeysVerified: 2,
    });
  });
});

describe("parseMarkSchemeText", () => {
  it("reads answers and guidance, one question per line", () => {
    const { entries, errors } = parseMarkSchemeText(`
# Paper 1 answers
1: 71
12a: 3/4; 0.75 | Accept any equivalent fraction; Do not accept 0.7
`);

    expect(errors).toEqual([]);
    expect(entries).toEqual([
      { question_number: "1", accepted_answers: ["71"], marking_guidance: [] },
      {
        question_number: "12a",
        accepted_answers: ["3/4", "0.75"],
        marking_guidance: ["Accept any equivalent fraction", "Do not accept 0.7"],
      },
    ]);
  });

  it("reports every line it cannot read", () => {
    const { entries, errors } = parseMarkSchemeText("71\n2:\n3: 5\n3: 6\nquestion 4: 7");

    expect(entries).toHaveLength(1);
    expect(errors).toEqual([
      "Line 1: write the question number, a colon, then the answer.",
      "Line 2: question 2 needs at least one accepted answer.",
      "Line 4: question 3 appears more than once.",
      'Line 5: "question 4" is not a question number.',
    ]);
  });
});

describe("summariseBulkResult", () => {
  it("lists only the counts that happened", () => {
    expect(summariseBulkResult({ verified: 3, already_verified: 0, skipped: 0 })).toBe("3 verified");
    expect(summariseBulkResult({ verified: 1, already_verified: 2, skipped: 1 })).toBe(
      "1 verified · 2 already verified · 1 skipped"
    );
  });
});
