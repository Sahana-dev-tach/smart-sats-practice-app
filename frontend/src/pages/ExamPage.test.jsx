import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { saveAnswer, submitPracticeSession } from "../services/api";
import { loadExam } from "../services/exam";
import { SAM, renderApp } from "../test/renderApp";

vi.mock("../services/api", () => ({
  saveAnswer: vi.fn(),
  submitPracticeSession: vi.fn(),
  getErrorMessage: vi.fn(() => "You're offline. Check your internet connection and try again."),
}));
vi.mock("../services/exam", () => ({ loadExam: vi.fn() }));
vi.mock("../services/results", () => ({ loadResults: vi.fn(() => new Promise(() => {})) })); // stays loading

const QUESTIONS = [
  { id: "q1", question_number: "1", question_text: "347 + 568 =", marks: 1, show_your_method: false },
  { id: "q2", question_number: "2", question_text: "48 × 7 =", marks: 1, show_your_method: false },
  { id: "q3", question_number: "3", question_text: "236 × 24", marks: 2, show_your_method: true },
];

function makeSession(changes = {}) {
  return {
    id: "session-1",
    student_id: SAM.id,
    paper_title: "Sample Arithmetic Paper",
    mode: "untimed",
    status: "in_progress",
    ends_at: null,
    questions: QUESTIONS,
    ...changes,
  };
}

function openExam(session = makeSession(), savedAnswers = {}) {
  loadExam.mockResolvedValue({ session, savedAnswers });
  renderApp("/exam/session-1", { student: SAM });
}

describe("ExamPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    saveAnswer.mockResolvedValue({});
    submitPracticeSession.mockResolvedValue({ status: "completed" });
  });

  it("shows the first question with a big answer box and keypad", async () => {
    openExam();

    expect(await screen.findByText("347 + 568 =")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Sample Arithmetic Paper" })).toBeInTheDocument();
    expect(screen.getByLabelText("Your answer")).toHaveValue("");
    expect(screen.getByRole("group", { name: "Number keypad" })).toBeInTheDocument();
    expect(screen.getByText("0 of 3 answered")).toBeInTheDocument();
    expect(screen.queryByRole("timer")).not.toBeInTheDocument(); // untimed
    expect(loadExam).toHaveBeenCalledWith("session-1");
  });

  it("carries on from the first blank question with saved answers filled in", async () => {
    openExam(makeSession(), { q1: "915" });

    expect(await screen.findByText("48 × 7 =")).toBeInTheDocument();
    expect(screen.getByText("1 of 3 answered")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Question 1, answered" })).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /previous/i }));
    expect(screen.getByLabelText("Your answer")).toHaveValue("915");
  });

  it("saves the answer to the server when moving to the next question", async () => {
    openExam();
    const user = userEvent.setup();

    await user.type(await screen.findByLabelText("Your answer"), "915");
    await user.click(screen.getByRole("button", { name: /next/i }));

    expect(saveAnswer).toHaveBeenCalledWith("session-1", "q1", "915");
    expect(screen.getByText("48 × 7 =")).toBeInTheDocument();
    expect(screen.getByText("1 of 3 answered")).toBeInTheDocument();
  });

  it("types with the on-screen keypad", async () => {
    openExam();
    const user = userEvent.setup();
    const keypad = within(await screen.findByRole("group", { name: "Number keypad" }));

    await user.click(keypad.getByRole("button", { name: "5" }));
    await user.click(keypad.getByRole("button", { name: "fraction line" }));
    await user.click(keypad.getByRole("button", { name: "8" }));
    await user.click(keypad.getByRole("button", { name: "9" }));
    await user.click(keypad.getByRole("button", { name: /delete/i }));

    expect(screen.getByLabelText("Your answer")).toHaveValue("5/8");
  });

  it("jumps to a question from the numbered bubbles", async () => {
    openExam();
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "Question 3" }));

    expect(screen.getByText("236 × 24")).toBeInTheDocument();
    expect(screen.getByText(/use paper for your working/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /finish/i })).toBeInTheDocument();
  });

  it("lists blank questions before submitting, then shows the results", async () => {
    openExam(makeSession(), { q1: "915", q3: "5664" });
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: /i've finished/i }));

    expect(screen.getByRole("heading", { name: /ready to finish/i })).toBeInTheDocument();
    expect(screen.getByText("You've answered 2 out of 3 questions.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "2" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /submit my answers/i }));

    expect(submitPracticeSession).toHaveBeenCalledWith("session-1", true);
    expect(await screen.findByText(/adding up your marks/i)).toBeInTheDocument();
  });

  it("does not submit while an answer is not saved", async () => {
    saveAnswer.mockRejectedValue(new Error("Network Error"));
    openExam();
    const user = userEvent.setup();

    await user.type(await screen.findByLabelText("Your answer"), "915");
    await user.click(screen.getByRole("button", { name: /i've finished/i }));
    await user.click(screen.getByRole("button", { name: /submit my answers/i }));

    expect(await screen.findByText(/some answers aren't saved yet/i)).toBeInTheDocument();
    expect(submitPracticeSession).not.toHaveBeenCalled();
  });

  it("shows the timer for a timed paper", async () => {
    const inTenMinutes = new Date(Date.now() + 10 * 60 * 1000 - 500).toISOString();
    openExam(makeSession({ mode: "timed", ends_at: inTenMinutes }));

    expect(await screen.findByRole("timer")).toHaveTextContent("10:00");
  });

  it("submits automatically when time is up", async () => {
    const aMinuteAgo = new Date(Date.now() - 60 * 1000).toISOString();
    openExam(makeSession({ mode: "timed", ends_at: aMinuteAgo }), { q1: "915" });

    expect(await screen.findByRole("heading", { name: /time's up/i })).toBeInTheDocument();
    expect(await screen.findByText(/adding up your marks/i)).toBeInTheDocument();
    expect(submitPracticeSession).toHaveBeenCalledTimes(1);
    expect(submitPracticeSession).toHaveBeenCalledWith("session-1", true);
  });

  it("saves and goes back to the dashboard on exit", async () => {
    openExam();
    const user = userEvent.setup();

    await user.type(await screen.findByLabelText("Your answer"), "915");
    await user.click(screen.getByRole("button", { name: /save and exit/i }));

    expect(saveAnswer).toHaveBeenCalledWith("session-1", "q1", "915");
    expect(await screen.findByRole("heading", { name: "Hi, Sam!" })).toBeInTheDocument();
  });

  it("explains when the paper is already finished", async () => {
    openExam(makeSession({ status: "completed" }));

    expect(await screen.findByRole("heading", { name: /already finished/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /see my results/i })).toHaveAttribute("href", "/results/session-1");
  });

  it("will not open another student's paper", async () => {
    openExam(makeSession({ student_id: "someone-else" }));

    expect(await screen.findByRole("heading", { name: /belongs to someone else/i })).toBeInTheDocument();
    expect(screen.queryByLabelText("Your answer")).not.toBeInTheDocument();
  });
});
