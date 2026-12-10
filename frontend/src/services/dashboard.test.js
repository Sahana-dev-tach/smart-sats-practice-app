import { describe, expect, it, vi } from "vitest";
import { getSessionResults, getStudentWeakTopics, listPracticeSessions } from "./api";
import { loadDashboard } from "./dashboard";

vi.mock("./api", () => ({
  listPracticeSessions: vi.fn(),
  getStudentWeakTopics: vi.fn(),
  getSessionResults: vi.fn((id) => Promise.resolve({ session_id: id })),
}));

describe("loadDashboard", () => {
  it("gathers sessions, the latest three results and weak topics", async () => {
    listPracticeSessions.mockResolvedValue([
      { id: "p1", status: "in_progress" },
      { id: "c1", status: "completed" },
      { id: "c2", status: "completed" },
      { id: "c3", status: "completed" },
      { id: "c4", status: "completed" },
    ]);
    getStudentWeakTopics.mockResolvedValue({ weak_topics: ["Fractions"] });

    const dashboard = await loadDashboard("student-1");

    expect(listPracticeSessions).toHaveBeenCalledWith("student-1");
    expect(dashboard.inProgress.map((s) => s.id)).toEqual(["p1"]);
    expect(dashboard.completedCount).toBe(4);
    expect(getSessionResults.mock.calls.map(([id]) => id)).toEqual(["c1", "c2", "c3"]);
    expect(dashboard.recentResults.map((r) => r.session_id)).toEqual(["c1", "c2", "c3"]);
    expect(dashboard.weakTopics).toEqual(["Fractions"]);
  });
});
