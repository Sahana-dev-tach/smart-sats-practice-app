import { screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { loadProgress } from "../services/progress";
import { SAM, renderApp } from "../test/renderApp";

vi.mock("../services/api", () => ({
  getErrorMessage: vi.fn(() => "We couldn't reach Smart SATs Practice. Please try again in a moment."),
}));
vi.mock("../services/progress", () => ({ loadProgress: vi.fn() }));

function result(id, percentage, completedAt) {
  return {
    session_id: id,
    paper_title: `Paper ${id}`,
    completed_at: completedAt,
    marks_awarded: Math.round((percentage / 100) * 20),
    total_marks: 20,
    percentage,
    marking_complete: true,
  };
}

const FRACTIONS = {
  topic_id: "t1",
  topic_name: "Fractions",
  marks_awarded: 1,
  marks_available: 4,
  percentage: 25,
  needs_improvement: true,
};
const ADDITION = {
  topic_id: "t2",
  topic_name: "Addition",
  marks_awarded: 3,
  marks_available: 3,
  percentage: 100,
  needs_improvement: false,
};

const PROGRESS = {
  completedCount: 2,
  history: [result("b", 80, "2026-12-07T10:00:00Z"), result("a", 45, "2026-12-01T10:00:00Z")], // newest first
  topics: [FRACTIONS, ADDITION],
  topicsToPractise: [FRACTIONS],
};

describe("ProgressPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows the topics to practise with a way to practise them", async () => {
    loadProgress.mockResolvedValue(PROGRESS);
    renderApp("/progress", { student: SAM });

    const practise = within(await screen.findByRole("region", { name: "Topics to practise" }));
    expect(practise.getByRole("heading", { name: "Fractions" })).toBeInTheDocument();
    expect(practise.queryByText("Addition")).not.toBeInTheDocument();
    expect(practise.getByRole("link", { name: /practise with ollie/i })).toHaveAttribute(
      "href",
      "/tutor?topic=Fractions"
    );
    expect(loadProgress).toHaveBeenCalledWith(SAM.id);
  });

  it("draws the scores oldest first, with each score readable", async () => {
    loadProgress.mockResolvedValue(PROGRESS);
    renderApp("/progress", { student: SAM });

    const chart = await screen.findByRole("figure", { name: /your scores on your last 2 papers/i });
    const bars = within(chart).getAllByRole("listitem", { name: /paper/i });
    expect(bars.map((bar) => bar.getAttribute("aria-label"))).toEqual([
      "Paper a, 1 Dec: 45%",
      "Paper b, 7 Dec: 80%",
    ]);
    expect(within(chart).getByText("80%", { selector: ".score-chart__value" })).toBeInTheDocument();
  });

  it("lists every topic and every paper", async () => {
    loadProgress.mockResolvedValue(PROGRESS);
    renderApp("/progress", { student: SAM });

    const topics = within(await screen.findByRole("region", { name: "All your topics" }));
    expect(topics.getByText("Addition")).toBeInTheDocument();
    expect(topics.getByText("Fractions")).toBeInTheDocument();

    expect(screen.getByRole("link", { name: /paper a/i })).toHaveAttribute("href", "/results/a");
    expect(screen.getByRole("link", { name: /paper b/i })).toHaveAttribute("href", "/results/b");
    expect(screen.getByText("Papers completed")).toBeInTheDocument();
  });

  it("celebrates when no topics need practice", async () => {
    loadProgress.mockResolvedValue({ ...PROGRESS, topicsToPractise: [] });
    renderApp("/progress", { student: SAM });

    expect(await screen.findByText(/no topics need extra practice/i)).toBeInTheDocument();
  });

  it("invites the student to finish a first paper", async () => {
    loadProgress.mockResolvedValue({ completedCount: 0, history: [], topics: [], topicsToPractise: [] });
    renderApp("/progress", { student: SAM });

    expect(await screen.findByRole("heading", { name: /nothing here yet/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /choose a paper/i })).toHaveAttribute("href", "/papers");
    expect(screen.queryByRole("figure")).not.toBeInTheDocument();
  });

  it("shows a friendly message when the server can't be reached", async () => {
    loadProgress.mockRejectedValue(new Error("Network Error"));
    renderApp("/progress", { student: SAM });

    expect(await screen.findByText(/couldn't reach/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument();
  });
});
