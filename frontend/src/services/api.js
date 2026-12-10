/*
  All calls to the FastAPI backend go through this file.
  Components never call Axios directly: they call the functions below.

  The app calls /api/...; in development Vite forwards these calls to
  FastAPI (see vite.config.js). No keys or secrets live in the frontend:
  the backend holds them.
*/

import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  timeout: 30000, // 30 seconds
});

/*
  Turn any error from an API call into a short, friendly sentence
  that can be shown to a child.
*/
export function getErrorMessage(error) {
  // No reply at all: offline, server stopped, or too slow.
  if (!error?.response) {
    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      return "You're offline. Check your internet connection and try again.";
    }
    if (error?.code === "ECONNABORTED") {
      return "This is taking a long time. Please try again.";
    }
    return "We couldn't reach Smart SATs Practice. Please try again in a moment.";
  }

  const { status, data } = error.response;

  // FastAPI's own messages are short and friendly, e.g. "Student not found."
  if (typeof data?.detail === "string") {
    return data.detail;
  }
  if (status === 422) {
    return "Something in your answer isn't quite right. Please check it and try again.";
  }
  if (status >= 500) {
    return "Something went wrong on our side. Please try again in a moment.";
  }
  return "Something went wrong. Please try again.";
}

/* --- Health ------------------------------------------------------------- */

export async function checkHealth() {
  const response = await api.get("/health");
  return response.data;
}

/* --- Student profiles -------------------------------------------------- */

export async function listStudents() {
  const response = await api.get("/students");
  return response.data;
}

export async function createStudent(name, yearGroup) {
  const response = await api.post("/students", { name, year_group: yearGroup });
  return response.data;
}

/* --- Papers ------------------------------------------------------------ */

export async function listPublishedPapers() {
  const response = await api.get("/papers/published");
  return response.data;
}

/* --- Practice sessions and results ----------------------------------- */

export async function listPracticeSessions(studentId) {
  const response = await api.get("/practice-sessions", { params: { student_id: studentId } });
  return response.data;
}

/*
  Start a practice session. timeLimitMinutes is only sent for timed papers,
  because the backend refuses a time limit on an untimed session.
*/
export async function createPracticeSession(studentId, paperId, mode, timeLimitMinutes) {
  const body = { student_id: studentId, paper_id: paperId, mode };
  if (mode === "timed") body.time_limit_minutes = timeLimitMinutes;

  const response = await api.post("/practice-sessions", body);
  return response.data;
}

export async function getPracticeSession(sessionId) {
  const response = await api.get(`/practice-sessions/${sessionId}`);
  return response.data;
}

export async function getAnswerSheet(sessionId) {
  const response = await api.get(`/practice-sessions/${sessionId}/answers`);
  return response.data;
}

/* Save (or clear, with "") the answer to one question. */
export async function saveAnswer(sessionId, questionId, answerText) {
  const response = await api.put(`/practice-sessions/${sessionId}/answers/${questionId}`, {
    answer_text: answerText,
  });
  return response.data;
}

/* Finish the paper. confirmIncomplete must be true if some questions are blank. */
export async function submitPracticeSession(sessionId, confirmIncomplete) {
  const response = await api.post(`/practice-sessions/${sessionId}/submit`, {
    confirm_incomplete: confirmIncomplete,
  });
  return response.data;
}

export async function getSessionResults(sessionId) {
  const response = await api.get(`/practice-sessions/${sessionId}/results`);
  return response.data;
}

export async function getSessionWeakTopics(sessionId) {
  const response = await api.get(`/practice-sessions/${sessionId}/weak-topics`);
  return response.data;
}

export async function getStudentWeakTopics(studentId) {
  const response = await api.get(`/students/${studentId}/weak-topics`);
  return response.data;
}

/* --- AI tutor --------------------------------------------------------------
  The AI can take a while to think, so these calls wait longer.
  Replies refused by the backend's guardrails still arrive normally, with a
  friendly `message` and a `blocked_reason`.
*/

const AI_TIMEOUT = 90000; // 90 seconds

export async function askTutor(studentId, message, sessionId = null) {
  const response = await api.post(
    "/ai-tutor/ask",
    { student_id: studentId, message, session_id: sessionId },
    { timeout: AI_TIMEOUT }
  );
  return response.data;
}

export async function suggestPracticeQuestions(studentId, message = null, questionCount = 5) {
  const response = await api.post(
    "/ai-tutor/practice-questions",
    { student_id: studentId, message, question_count: questionCount },
    { timeout: AI_TIMEOUT }
  );
  return response.data;
}

export async function getSessionFeedback(sessionId) {
  const response = await api.post(`/ai-tutor/sessions/${sessionId}/feedback`, {}, { timeout: AI_TIMEOUT });
  return response.data;
}

export async function explainQuestion(sessionId, questionNumber) {
  const response = await api.post(
    `/ai-tutor/sessions/${sessionId}/questions/${encodeURIComponent(questionNumber)}/explanation`,
    {},
    { timeout: AI_TIMEOUT }
  );
  return response.data;
}

export async function getSimilarQuestions(sessionId, questionNumber, count = 3) {
  const response = await api.post(
    `/ai-tutor/sessions/${sessionId}/questions/${encodeURIComponent(questionNumber)}/similar-questions`,
    { count },
    { timeout: AI_TIMEOUT }
  );
  return response.data;
}

export default api;
