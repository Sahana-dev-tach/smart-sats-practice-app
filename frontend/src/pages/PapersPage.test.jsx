import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createPracticeSession } from "../services/api";
import { loadPaperChoices } from "../services/papers";
import { SAM, renderApp } from "../test/renderApp";

vi.mock("../services/api", () => ({
  createPracticeSession: vi.fn(),
  getErrorMessage: vi.fn(() => "We couldn't reach Smart SATs Practice. Please try again in a moment."),
}));
vi.mock("../services/papers", () => ({ loadPaperChoices: vi.fn() }));
vi.mock("../services/exam", () => ({ loadExam: vi.fn(() => new Promise(() => {})) })); // exam stays loading

const PAPER = {
  paper_id: "paper-1",
  title: "Sample Arithmetic Paper",
  question_count: 15,
  total_marks: 17,
  inProgressSession: null,
  timesCompleted: 0,
};

describe("PapersPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("lists the published papers", async () => {
    loadPaperChoices.mockResolvedValue([PAPER]);
    renderApp("/papers", { student: SAM });

    expect(await screen.findByRole("heading", { name: "Sample Arithmetic Paper" })).toBeInTheDocument();
    expect(screen.getByText("15 questions · 17 marks")).toBeInTheDocument();
    expect(loadPaperChoices).toHaveBeenCalledWith(SAM.id);
  });

  it("explains when no papers are published yet", async () => {
    loadPaperChoices.mockResolvedValue([]);
    renderApp("/papers", { student: SAM });

    expect(await screen.findByText(/no papers ready yet/i)).toBeInTheDocument();
  });

  it("offers Carry on for a paper already started", async () => {
    loadPaperChoices.mockResolvedValue([{ ...PAPER, inProgressSession: { id: "session-9" }, timesCompleted: 2 }]);
    renderApp("/papers", { student: SAM });

    expect(await screen.findByRole("link", { name: /carry on/i })).toHaveAttribute("href", "/exam/session-9");
    expect(screen.getByText("Done 2 times")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /start/i })).not.toBeInTheDocument();
  });

  it("starts an untimed paper and opens the exam", async () => {
    loadPaperChoices.mockResolvedValue([PAPER]);
    createPracticeSession.mockResolvedValue({ id: "new-session" });
    renderApp("/papers", { student: SAM });
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "Start" }));
    expect(screen.getByRole("button", { name: /untimed/i })).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByText(/how long/i)).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /start paper/i }));

    expect(createPracticeSession).toHaveBeenCalledWith(SAM.id, "paper-1", "untimed", 30);
    expect(await screen.findByText(/getting your paper ready/i)).toBeInTheDocument();
  });

  it("starts a timed paper with the chosen time", async () => {
    loadPaperChoices.mockResolvedValue([PAPER]);
    createPracticeSession.mockResolvedValue({ id: "new-session" });
    renderApp("/papers", { student: SAM });
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "Start" }));
    await user.click(screen.getByRole("button", { name: /^timed/i }));
    expect(screen.getByRole("button", { name: "30 minutes" })).toHaveAttribute("aria-pressed", "true");

    await user.click(screen.getByRole("button", { name: "45 minutes" }));
    await user.click(screen.getByRole("button", { name: /start paper/i }));

    expect(createPracticeSession).toHaveBeenCalledWith(SAM.id, "paper-1", "timed", 45);
  });

  it("goes back to the list when cancelled", async () => {
    loadPaperChoices.mockResolvedValue([PAPER]);
    renderApp("/papers", { student: SAM });
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "Start" }));
    await user.click(screen.getByRole("button", { name: "Cancel" }));

    expect(screen.getByRole("button", { name: "Start" })).toBeInTheDocument();
    expect(createPracticeSession).not.toHaveBeenCalled();
  });

  it("refreshes the list when the paper was already started elsewhere", async () => {
    loadPaperChoices.mockResolvedValue([PAPER]);
    createPracticeSession.mockRejectedValue({ response: { status: 409 } });
    renderApp("/papers", { student: SAM });
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "Start" }));
    await user.click(screen.getByRole("button", { name: /start paper/i }));

    expect(await screen.findByText(/press carry on/i)).toBeInTheDocument();
    expect(loadPaperChoices).toHaveBeenCalledTimes(2);
  });

  it("shows a friendly message when the server can't be reached", async () => {
    loadPaperChoices.mockRejectedValue(new Error("Network Error"));
    renderApp("/papers", { student: SAM });

    expect(await screen.findByText(/couldn't reach/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument();
  });
});
