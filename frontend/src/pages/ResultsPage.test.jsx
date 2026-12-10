import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { loadResults } from "../services/results";
import { SAM, renderApp } from "../test/renderApp";

vi.mock("../services/api", () => ({
  getErrorMessage: vi.fn(() => "Weak topics are available once the exam has been submitted."),
}));
vi.mock("../services/results", () => ({ loadResults: vi.fn() }));

function makeQuestion(number, changes) {
  return {
    question_id: `q${number}`,
    question_number: String(number),
    question_text: `Question text ${number}`,
    question_type: "addition",
    answer_text: "1",
    marks_available: 1,
    marks_awarded: 1,
    is_correct: true,
    accepted_answers: ["1"],
    marking_guidance: [],
    notes: [],
    ...changes,
  };
}

const RESULTS = {
  session_id: "session-1",
  paper_title: "Sample Arithmetic Paper",
  total_marks: 4,
  marks_awarded: 1,
  percentage: 25,
  marking_complete: true,
  unmarked_marks: 0,
  question_count: 3,
  correct_count: 1,
  incorrect_count: 2,
  unanswered_count: 1,
  questions: [
    makeQuestion(1, { question_text: "347 + 568 =", answer_text: "915", accepted_answers: ["915"] }),
    makeQuestion(2, {
      question_text: "3/4 − 1/8 =",
      answer_text: "2/4",
      marks_awarded: 0,
      is_correct: false,
      accepted_answers: ["5/8", "10/16"],
    }),
    makeQuestion(3, {
      question_text: "236 × 24",
      answer_text: null,
      marks_available: 2,
      marks_awarded: 0,
      is_correct: false,
      accepted_answers: ["5664"],
      notes: ["The method mark was not assessed."],
    }),
  ],
};

const TOPICS = [
  {
    topic_id: "t1",
    topic_name: "Addition",
    marks_available: 1,
    marks_awarded: 1,
    percentage: 100,
    needs_improvement: false,
  },
  {
    topic_id: "t2",
    topic_name: "Fractions",
    marks_available: 1,
    marks_awarded: 0,
    percentage: 0,
    needs_improvement: true,
  },
];

function openResults(data = {}) {
  loadResults.mockResolvedValue({ studentId: SAM.id, results: RESULTS, topics: TOPICS, ...data });
  renderApp("/results/session-1", { student: SAM });
}

describe("ResultsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows the official score and percentage", async () => {
    openResults();

    expect(await screen.findByRole("heading", { name: "Well done for finishing!" })).toBeInTheDocument();
    expect(screen.getAllByText("1 out of 4 marks").length).toBeGreaterThan(0);
    expect(screen.getByText("25%")).toBeInTheDocument();
    expect(screen.getByText(/1 correct/)).toBeInTheDocument();
    expect(screen.getByText(/2 to look at/)).toBeInTheDocument();
    expect(screen.getByText(/1 left blank/)).toBeInTheDocument();
    expect(loadResults).toHaveBeenCalledWith("session-1");
  });

  it("cheers a high score", async () => {
    openResults({ results: { ...RESULTS, marks_awarded: 4, percentage: 100 } });

    expect(await screen.findByRole("heading", { name: "Brilliant work!" })).toBeInTheDocument();
  });

  it("shows how the student did in each topic", async () => {
    openResults();

    const topics = within(await screen.findByRole("region", { name: /each topic/i }));
    expect(topics.getByText("Addition")).toBeInTheDocument();
    expect(topics.getByText("Fractions")).toBeInTheDocument();
    expect(topics.getAllByText("Practise this")).toHaveLength(1);
    expect(topics.getByText("0/1 · 0%")).toBeInTheDocument();
  });

  it("shows each answer next to the official answer", async () => {
    openResults();

    const wrong = (await screen.findByText("3/4 − 1/8 =")).closest("li");
    expect(within(wrong).getByText("Not quite")).toBeInTheDocument();
    expect(within(wrong).getByText("2/4")).toBeInTheDocument();
    expect(within(wrong).getByText("5/8 or 10/16")).toBeInTheDocument();
    expect(within(wrong).getByRole("link", { name: /ask ollie/i })).toHaveAttribute(
      "href",
      "/tutor?session=session-1&question=2"
    );

    const right = screen.getByText("347 + 568 =").closest("li");
    expect(within(right).getByText("Correct")).toBeInTheDocument();
    expect(within(right).queryByText("Correct answer")).not.toBeInTheDocument();
    expect(within(right).queryByRole("link", { name: /ask ollie/i })).not.toBeInTheDocument();

    const blank = screen.getByText("236 × 24").closest("li");
    expect(within(blank).getByText("Left blank")).toBeInTheDocument();
    expect(within(blank).getByText("The method mark was not assessed.")).toBeInTheDocument();
  });

  it("can show only the questions to look at", async () => {
    openResults();
    const user = userEvent.setup();

    await user.click(await screen.findByRole("button", { name: "To look at" }));

    expect(screen.queryByText("347 + 568 =")).not.toBeInTheDocument();
    expect(screen.getByText("3/4 − 1/8 =")).toBeInTheDocument();
    expect(screen.getByText("236 × 24")).toBeInTheDocument();
  });

  it("says when marks still need checking by an adult", async () => {
    openResults({ results: { ...RESULTS, marking_complete: false, unmarked_marks: 2 } });

    expect(await screen.findByText(/2 marks still need checking by an adult/i)).toBeInTheDocument();
  });

  it("will not show another student's results", async () => {
    openResults({ studentId: "someone-else" });

    expect(await screen.findByRole("heading", { name: /belong to someone else/i })).toBeInTheDocument();
    expect(screen.queryByText("25%")).not.toBeInTheDocument();
  });

  it("shows the backend's message when results are not ready", async () => {
    loadResults.mockRejectedValue({ response: { status: 409 } });
    renderApp("/results/session-1", { student: SAM });

    expect(await screen.findByText(/once the exam has been submitted/i)).toBeInTheDocument();
  });
});
