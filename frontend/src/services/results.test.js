import { describe, expect, it, vi } from "vitest";
import { getPracticeSession, getSessionResults, getSessionWeakTopics } from "./api";
import { loadResults } from "./results";

vi.mock("./api", () => ({
  getPracticeSession: vi.fn(),
  getSessionResults: vi.fn(),
  getSessionWeakTopics: vi.fn(),
}));

describe("loadResults", () => {
  it("gathers the official results, topic scores and whose paper it is", async () => {
    getPracticeSession.mockResolvedValue({ id: "s1", student_id: "student-1" });
    getSessionResults.mockResolvedValue({ session_id: "s1", marks_awarded: 12 });
    getSessionWeakTopics.mockResolvedValue({ topics: [{ topic_name: "Fractions" }] });

    const data = await loadResults("s1");

    expect(getSessionResults).toHaveBeenCalledWith("s1");
    expect(getSessionWeakTopics).toHaveBeenCalledWith("s1");
    expect(data).toEqual({
      studentId: "student-1",
      results: { session_id: "s1", marks_awarded: 12 },
      topics: [{ topic_name: "Fractions" }],
    });
  });
});
