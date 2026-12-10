import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { loadDashboard } from "../services/dashboard";
import { SAM, renderApp } from "../test/renderApp";

vi.mock("../services/api", () => ({
  getErrorMessage: vi.fn(() => "We couldn't reach Smart SATs Practice. Please try again in a moment."),
}));
vi.mock("../services/dashboard", () => ({ loadDashboard: vi.fn() }));

const RESULT = {
  session_id: "s1",
  paper_title: "2025 KS2 Maths Paper 1",
  completed_at: "2026-12-01T10:00:00Z",
  marks_awarded: 30,
  total_marks: 40,
  percentage: 75,
  marking_complete: true,
};

describe("DashboardPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("greets the student and shows their official results", async () => {
    loadDashboard.mockResolvedValue({
      inProgress: [],
      completedCount: 4,
      recentResults: [RESULT],
      weakTopics: ["Fractions", "Long division"],
    });
    renderApp("/dashboard", { student: SAM });

    expect(screen.getByRole("heading", { name: "Hi, Sam!" })).toBeInTheDocument();
    expect(await screen.findByText("Papers completed")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getAllByText("75%")).toHaveLength(2); // latest score and the result card
    expect(screen.getByText("30 out of 40 marks")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /2025 ks2 maths paper 1/i })).toHaveAttribute("href", "/results/s1");
    expect(screen.getByText("Fractions")).toBeInTheDocument();
    expect(loadDashboard).toHaveBeenCalledWith(SAM.id);
  });

  it("offers to carry on a paper in progress", async () => {
    loadDashboard.mockResolvedValue({
      inProgress: [{ id: "s9", paper_title: "2025 KS2 Maths Paper 1" }],
      completedCount: 0,
      recentResults: [],
      weakTopics: [],
    });
    renderApp("/dashboard", { student: SAM });

    expect(await screen.findByRole("link", { name: "Carry on" })).toHaveAttribute("href", "/exam/s9");
  });

  it("says when a result is still being marked", async () => {
    loadDashboard.mockResolvedValue({
      inProgress: [],
      completedCount: 1,
      recentResults: [{ ...RESULT, marking_complete: false }],
      weakTopics: [],
    });
    renderApp("/dashboard", { student: SAM });

    expect(await screen.findByText("Being marked")).toBeInTheDocument();
    expect(screen.getByText("30 out of 40 marks so far")).toBeInTheDocument();
  });

  it("encourages a new student", async () => {
    loadDashboard.mockResolvedValue({ inProgress: [], completedCount: 0, recentResults: [], weakTopics: [] });
    renderApp("/dashboard", { student: SAM });

    expect(await screen.findByText(/haven't finished a paper yet/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /start a paper/i })).toHaveAttribute("href", "/papers");
  });

  it("shows a friendly error and can try again", async () => {
    loadDashboard
      .mockRejectedValueOnce(new Error("Network Error"))
      .mockResolvedValueOnce({ inProgress: [], completedCount: 2, recentResults: [], weakTopics: [] });
    renderApp("/dashboard", { student: SAM });

    expect(await screen.findByRole("alert")).toHaveTextContent(/couldn't reach/i);
    await userEvent.click(screen.getByRole("button", { name: /try again/i }));

    expect(await screen.findByText("2")).toBeInTheDocument();
  });
});
