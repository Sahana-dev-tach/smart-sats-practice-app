import { describe, expect, it, vi } from "vitest";
import { createPracticeSession, listPracticeSessions, listPublishedPapers } from "./api";
import { loadPaperChoices } from "./papers";

vi.mock("./api", async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    listPublishedPapers: vi.fn(),
    listPracticeSessions: vi.fn(),
  };
});

describe("loadPaperChoices", () => {
  it("adds the student's own progress to each published paper", async () => {
    listPublishedPapers.mockResolvedValue([
      { paper_id: "a", title: "Paper A" },
      { paper_id: "b", title: "Paper B" },
    ]);
    listPracticeSessions.mockResolvedValue([
      { id: "s1", paper_id: "a", status: "in_progress" },
      { id: "s2", paper_id: "a", status: "completed" },
      { id: "s3", paper_id: "b", status: "completed" },
      { id: "s4", paper_id: "b", status: "completed" },
    ]);

    const papers = await loadPaperChoices("student-1");

    expect(listPracticeSessions).toHaveBeenCalledWith("student-1");
    expect(papers[0]).toMatchObject({ paper_id: "a", timesCompleted: 1, inProgressSession: { id: "s1" } });
    expect(papers[1]).toMatchObject({ paper_id: "b", timesCompleted: 2, inProgressSession: null });
  });
});

describe("createPracticeSession", () => {
  it("only sends a time limit for timed papers", async () => {
    const { default: api } = await import("./api");
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: { id: "new" } });

    await createPracticeSession("st", "pa", "untimed", 30);
    expect(post).toHaveBeenLastCalledWith("/practice-sessions", { student_id: "st", paper_id: "pa", mode: "untimed" });

    await createPracticeSession("st", "pa", "timed", 30);
    expect(post).toHaveBeenLastCalledWith("/practice-sessions", {
      student_id: "st",
      paper_id: "pa",
      mode: "timed",
      time_limit_minutes: 30,
    });

    post.mockRestore();
  });
});
