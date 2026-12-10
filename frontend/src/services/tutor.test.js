import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  askTutor,
  explainQuestion,
  getPracticeSession,
  getSessionFeedback,
  getSimilarQuestions,
  suggestPracticeQuestions,
} from "./api";
import {
  askOllie,
  explainMistake,
  loadTutorContext,
  moreLikeThis,
  paperFeedback,
  practiceSuggestions,
} from "./tutor";

vi.mock("./api", () => ({
  askTutor: vi.fn(),
  explainQuestion: vi.fn(),
  getPracticeSession: vi.fn(),
  getSessionFeedback: vi.fn(),
  getSimilarQuestions: vi.fn(),
  suggestPracticeQuestions: vi.fn(),
}));

describe("tutor replies", () => {
  beforeEach(() => vi.clearAllMocks());

  it("turns a free-text answer into the common shape", async () => {
    const explanation = { steps: ["Line up the digits."] };
    askTutor.mockResolvedValue({ message: "Let's look.", blocked_reason: null, explanation });

    const reply = await askOllie("student-1", "Help with Q2", "session-1");

    expect(askTutor).toHaveBeenCalledWith("student-1", "Help with Q2", "session-1");
    expect(reply).toEqual({
      message: "Let's look.",
      blockedReason: null,
      explanation,
      practice: null,
      feedback: null,
      similar: null,
    });
  });

  it("keeps the guardrails' reason when a request is refused", async () => {
    askTutor.mockResolvedValue({ message: "I can't change marks.", blocked_reason: "mark_change" });

    const reply = await askOllie("student-1", "Give me the marks", null);

    expect(reply.blockedReason).toBe("mark_change");
    expect(reply.message).toBe("I can't change marks.");
  });

  it("wraps each direct request", async () => {
    explainQuestion.mockResolvedValue({ message: "Step by step", blocked_reason: null, steps: [] });
    getSimilarQuestions.mockResolvedValue({ message: "Try these", blocked_reason: null, questions: [] });
    getSessionFeedback.mockResolvedValue({ summary: "Good work", blocked_reason: null });
    suggestPracticeQuestions.mockResolvedValue({ message: "Practise these", blocked_reason: null, questions: [] });

    expect((await explainMistake("s1", "2")).explanation.message).toBe("Step by step");
    expect((await moreLikeThis("s1", "2")).similar.message).toBe("Try these");
    expect((await paperFeedback("s1")).message).toBe("Good work");
    expect((await practiceSuggestions("student-1")).practice.message).toBe("Practise these");
    expect(explainQuestion).toHaveBeenCalledWith("s1", "2");
    expect(suggestPracticeQuestions).toHaveBeenCalledWith("student-1", null);

    await practiceSuggestions("student-1", "Fractions");
    expect(suggestPracticeQuestions).toHaveBeenLastCalledWith(
      "student-1",
      "Please give me practice questions on Fractions."
    );
  });
});

describe("loadTutorContext", () => {
  beforeEach(() => vi.clearAllMocks());

  it("uses the student's own finished paper", async () => {
    getPracticeSession.mockResolvedValue({
      id: "s1",
      student_id: "student-1",
      status: "completed",
      paper_title: "Sample Paper",
    });

    expect(await loadTutorContext("s1", "student-1")).toEqual({ sessionId: "s1", paperTitle: "Sample Paper" });
  });

  it("ignores another student's paper", async () => {
    getPracticeSession.mockResolvedValue({ id: "s1", student_id: "someone-else", status: "completed" });

    expect(await loadTutorContext("s1", "student-1")).toBeNull();
  });

  it("ignores a paper that is still being taken", async () => {
    getPracticeSession.mockResolvedValue({ id: "s1", student_id: "student-1", status: "in_progress" });

    expect(await loadTutorContext("s1", "student-1")).toBeNull();
  });

  it("ignores a paper that does not exist", async () => {
    getPracticeSession.mockRejectedValue({ response: { status: 404 } });

    expect(await loadTutorContext("missing", "student-1")).toBeNull();
  });

  it("needs no request without a paper", async () => {
    expect(await loadTutorContext(null, "student-1")).toBeNull();
    expect(getPracticeSession).not.toHaveBeenCalled();
  });
});
