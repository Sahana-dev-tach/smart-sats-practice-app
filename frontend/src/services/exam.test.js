import { describe, expect, it, vi } from "vitest";
import { getAnswerSheet, getPracticeSession } from "./api";
import { loadExam } from "./exam";

vi.mock("./api", () => ({
  getPracticeSession: vi.fn(),
  getAnswerSheet: vi.fn(),
}));

describe("loadExam", () => {
  it("returns the session and the answers already saved on the server", async () => {
    getPracticeSession.mockResolvedValue({ id: "s1", questions: [] });
    getAnswerSheet.mockResolvedValue({
      answers: [
        { question_id: "q1", answer_text: "915" },
        { question_id: "q2", answer_text: null },
      ],
    });

    const exam = await loadExam("s1");

    expect(getPracticeSession).toHaveBeenCalledWith("s1");
    expect(getAnswerSheet).toHaveBeenCalledWith("s1");
    expect(exam.session.id).toBe("s1");
    expect(exam.savedAnswers).toEqual({ q1: "915" }); // blanks are left out
  });
});
