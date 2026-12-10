import { describe, expect, it, vi } from "vitest";
import { getSessionResults, getStudentWeakTopics, listPracticeSessions } from "./api";
import { HISTORY_SHOWN, loadProgress } from "./progress";

vi.mock("./api", () => ({
  listPracticeSessions: vi.fn(),
  getStudentWeakTopics: vi.fn(),
  getSessionResults: vi.fn((id) => Promise.resolve({ session_id: id })),
}));

describe("loadProgress", () => {
  it("gathers recent results and the official topic report", async () => {
    const completed = Array.from({ length: 12 }, (_, index) => ({ id: `c${index}`, status: "completed" }));
    listPracticeSessions.mockResolvedValue([{ id: "p1", status: "in_progress" }, ...completed]);
    getStudentWeakTopics.mockResolvedValue({
      topics: [
        { topic_name: "Fractions", needs_improvement: true },
        { topic_name: "Addition", needs_improvement: false },
      ],
    });

    const progress = await loadProgress("student-1");

    expect(listPracticeSessions).toHaveBeenCalledWith("student-1");
    expect(getStudentWeakTopics).toHaveBeenCalledWith("student-1");
    expect(progress.completedCount).toBe(12);
    expect(progress.history).toHaveLength(HISTORY_SHOWN); // only the newest papers
    expect(progress.history[0].session_id).toBe("c0");
    expect(getSessionResults).not.toHaveBeenCalledWith("p1"); // unfinished papers have no results
    expect(progress.topics).toHaveLength(2);
    expect(progress.topicsToPractise.map((topic) => topic.topic_name)).toEqual(["Fractions"]);
  });
});
