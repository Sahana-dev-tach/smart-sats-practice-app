import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { SAM, renderApp } from "./test/renderApp";

// No real backend in these tests.
vi.mock("./services/api", () => ({
  listStudents: vi.fn().mockResolvedValue([]),
  getErrorMessage: vi.fn(() => "Error"),
}));
vi.mock("./services/dashboard", () => ({
  loadDashboard: vi.fn().mockResolvedValue({ inProgress: [], completedCount: 0, recentResults: [], weakTopics: [] }),
}));
vi.mock("./services/exam", () => ({
  loadExam: vi.fn().mockResolvedValue({
    session: {
      id: "abc",
      student_id: "11111111-1111-1111-1111-111111111111",
      paper_title: "Practice Paper",
      status: "in_progress",
      ends_at: null,
      questions: [{ id: "q1", question_number: "1", question_text: "2 + 2 =", marks: 1, show_your_method: false }],
    },
    savedAnswers: {},
  }),
}));
vi.mock("./services/results", () => ({
  loadResults: vi.fn(() => new Promise(() => {})), // stays loading
}));
vi.mock("./services/tutor", () => ({
  loadTutorContext: vi.fn().mockResolvedValue(null),
}));
vi.mock("./services/progress", () => ({
  loadProgress: vi.fn(() => new Promise(() => {})), // stays loading
}));
vi.mock("./services/papers", () => ({
  loadPaperChoices: vi.fn().mockResolvedValue([]),
}));

describe("routing", () => {
  it("shows the welcome screen without the navigation bar", () => {
    renderApp("/");

    expect(screen.getByRole("heading", { name: /welcome to smart sats practice/i })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Main" })).not.toBeInTheDocument();
  });

  it.each([
    ["/dashboard", /hi, sam/i],
    ["/papers", /choose a maths paper/i],
    ["/progress", /your progress/i],
  ])("shows %s with the navigation bar", (path, heading) => {
    renderApp(path, { student: SAM });

    expect(screen.getByRole("heading", { name: heading })).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getAllByRole("link")).toHaveLength(4);
  });

  it("shows results with the navigation bar", () => {
    renderApp("/results/123", { student: SAM });

    expect(screen.getByText(/adding up your marks/i)).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Main" })).toBeInTheDocument();
  });

  it("shows the AI tutor with the navigation bar", async () => {
    renderApp("/tutor", { student: SAM });

    expect(await screen.findByRole("heading", { name: "Ask Ollie" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Main" })).toBeInTheDocument();
  });

  it("marks the current page in the navigation bar", () => {
    renderApp("/papers", { student: SAM });

    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: /papers/i })).toHaveClass("active");
    expect(within(nav).getByRole("link", { name: /home/i })).not.toHaveClass("active");
  });

  it("keeps the exam screen free of navigation", async () => {
    renderApp("/exam/abc", { student: SAM });

    expect(await screen.findByRole("heading", { name: "Practice Paper" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Main" })).not.toBeInTheDocument();
  });

  it("shows a friendly page for unknown addresses", () => {
    renderApp("/no-such-page");

    expect(screen.getByRole("heading", { name: /can't find that page/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /go to the start/i })).toHaveAttribute("href", "/");
  });
});

describe("profiles", () => {
  it.each(["/dashboard", "/papers", "/exam/abc", "/results/1", "/tutor", "/progress"])(
    "sends %s to the welcome screen when no profile is chosen",
    (path) => {
      renderApp(path);

      expect(screen.getByRole("heading", { name: /who's practising today/i })).toBeInTheDocument();
    }
  );

  it("shows who is practising, and switching goes back to the welcome screen", async () => {
    renderApp("/dashboard", { student: SAM });

    expect(screen.getByText("Sam", { selector: ".student-chip__name" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /switch/i }));

    expect(screen.getByRole("heading", { name: /who's practising today/i })).toBeInTheDocument();
    expect(localStorage.getItem("smartSats.student")).toBeNull();
  });
});
