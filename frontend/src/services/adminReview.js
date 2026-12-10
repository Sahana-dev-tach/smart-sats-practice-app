/*
  Helpers for the admin review screens.

  These only describe what the backend reports, so the screens can show it
  clearly. The backend makes every decision: it checks each question again
  when verifying, and checks every rule again before publishing.
*/
import { getAdminPaper, listPaperQuestions } from "./api";

export const UNKNOWN_SYMBOL = "[?]";

export async function loadPaperReview(paperId) {
  const [paper, questions] = await Promise.all([getAdminPaper(paperId), listPaperQuestions(paperId)]);
  return { paper, questions };
}

/* What would stop this question from being verified (the backend checks the same). */
export function questionProblems(question) {
  const problems = [];
  if (!question.question_text?.trim()) {
    problems.push("Add the question text.");
  } else if (question.question_text.includes(UNKNOWN_SYMBOL)) {
    problems.push(`Replace every ${UNKNOWN_SYMBOL} with the symbol shown in the PDF.`);
  }
  if (question.marks == null) {
    problems.push("Enter the marks.");
  }
  return problems;
}

/* "pending", "blocked", "verified", "published" or "rejected": for badges and filters. */
export function questionState(question) {
  if (question.verification_status === "pending_review") {
    return questionProblems(question).length > 0 ? "blocked" : "pending";
  }
  return question.verification_status;
}

/* "missing", "pending" or "verified" */
export function markSchemeState(question) {
  if (!question.mark_scheme) return "missing";
  return question.mark_scheme.verification_status === "verified" ? "verified" : "pending";
}

export function isRequired(question) {
  return question.verification_status !== "rejected";
}

export function isQuestionVerified(question) {
  return ["verified", "published"].includes(question.verification_status);
}

/* Review progress, counting only the questions that are not rejected. */
export function reviewCounts(questions) {
  const required = questions.filter(isRequired);
  return {
    total: questions.length,
    required: required.length,
    rejected: questions.length - required.length,
    questionsVerified: required.filter(isQuestionVerified).length,
    blocked: required.filter((q) => questionState(q) === "blocked").length,
    answerKeysEntered: required.filter((q) => q.mark_scheme).length,
    answerKeysVerified: required.filter((q) => markSchemeState(q) === "verified").length,
  };
}

/* The order the questions appear in the paper. */
export function sortQuestions(questions) {
  return [...questions].sort((a, b) => a.order_index - b.order_index);
}

/* The lines of a text box, trimmed, without blank lines. */
export function splitLines(text) {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

/*
  Read an answer key typed or pasted from the official mark scheme.
  One question per line:

    1: 71
    12a: 3/4; 0.75 | Accept any equivalent fraction

  The number, a colon, then the accepted answers separated by ";".
  Marking guidance is optional, after "|", also separated by ";".
  Blank lines and lines starting with # are ignored.

  Returns { entries, errors }: nothing should be imported while there are errors.
*/
export function parseMarkSchemeText(text) {
  const entries = [];
  const errors = [];
  const seen = new Set();

  text.split("\n").forEach((rawLine, index) => {
    const line = rawLine.trim();
    const lineNumber = index + 1;
    if (!line || line.startsWith("#")) return;

    const colon = line.indexOf(":");
    if (colon < 1) {
      errors.push(`Line ${lineNumber}: write the question number, a colon, then the answer.`);
      return;
    }

    const questionNumber = line.slice(0, colon).trim();
    const [answerPart, guidancePart = ""] = line.slice(colon + 1).split("|");
    const acceptedAnswers = splitList(answerPart);

    if (questionNumber.length > 20 || /\s/.test(questionNumber)) {
      errors.push(`Line ${lineNumber}: "${questionNumber}" is not a question number.`);
    } else if (seen.has(questionNumber)) {
      errors.push(`Line ${lineNumber}: question ${questionNumber} appears more than once.`);
    } else if (acceptedAnswers.length === 0) {
      errors.push(`Line ${lineNumber}: question ${questionNumber} needs at least one accepted answer.`);
    } else {
      seen.add(questionNumber);
      entries.push({
        question_number: questionNumber,
        accepted_answers: acceptedAnswers,
        marking_guidance: splitList(guidancePart),
      });
    }
  });

  return { entries, errors };
}

function splitList(text) {
  return text
    .split(";")
    .map((item) => item.trim())
    .filter(Boolean);
}

/* "3 verified · 1 already verified · 2 skipped" */
export function summariseBulkResult(result) {
  const parts = [`${result.verified} verified`];
  if (result.already_verified) parts.push(`${result.already_verified} already verified`);
  if (result.skipped) parts.push(`${result.skipped} skipped`);
  return parts.join(" · ");
}

export function plural(count, word) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}
