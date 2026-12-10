/*
  All calls to the FastAPI backend go through this file.
  Components never call Axios directly: they call the functions below.

  The app calls /api/...; in development Vite forwards these calls to
  FastAPI (see vite.config.js). No keys or secrets live in the frontend:
  the backend holds them.
*/

import axios from "axios";
import { getAdminToken } from "./adminToken";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "/api",
  timeout: 30000, // 30 seconds
});

/*
  FastAPI always replies with JSON (or a file). A web page means the call
  never reached FastAPI: usually the dev server is not forwarding /api
  (see vite.config.js) and answered with the app itself. Treat that as an
  error, so no screen ever uses a web page as if it were data.
*/
export const NOT_API_RESPONSE = "NOT_API_RESPONSE";

export function rejectWebPages(response) {
  const contentType = String(response.headers?.["content-type"] || "");
  if (contentType.includes("text/html")) {
    const error = new Error("The API replied with a web page instead of data.");
    error.code = NOT_API_RESPONSE;
    return Promise.reject(error);
  }
  return response;
}

api.interceptors.response.use(rejectWebPages);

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

/* --- Admin: upload, review and publish papers ----------------------------
  Every admin call sends the admin token in the X-Admin-Token header. Admin
  replies include answer keys; like every API reply, they are never cached
  by the service worker. Messages for administrators are precise rather than
  child-friendly: see getAdminErrorMessage.
*/

const UPLOAD_TIMEOUT = 120000; // reading a whole paper can take a while

function adminConfig(config = {}) {
  return { ...config, headers: { ...config.headers, "X-Admin-Token": getAdminToken() } };
}

/*
  The exact reason an admin request failed: the backend's own message,
  every validation problem, or the first line of a publishing refusal
  (the blockers themselves are read with getPublishBlockers).
*/
export function getAdminErrorMessage(error) {
  if (error?.code === NOT_API_RESPONSE) {
    return (
      "The backend could not be reached: /api answered with a web page. Check the backend is running, " +
      "then restart the frontend with npm run dev in the frontend folder."
    );
  }
  if (!error?.response) {
    return getErrorMessage(error);
  }

  const { status, data } = error.response;
  if (status === 401) {
    return "The admin token was not accepted. Sign out and enter it again.";
  }
  if (typeof data?.detail === "string") {
    return data.detail;
  }
  if (typeof data?.detail?.message === "string") {
    return data.detail.message;
  }
  if (Array.isArray(data?.detail)) {
    return data.detail
      .map((problem) => `${problem.loc?.at(-1) ?? "value"}: ${problem.msg}`)
      .join(" ");
  }
  return getErrorMessage(error);
}

/* The blockers sent with a refused publish (409), or [] for any other error. */
export function getPublishBlockers(error) {
  const blockers = error?.response?.data?.detail?.blockers;
  return Array.isArray(blockers) ? blockers : [];
}

export async function listAllPapers() {
  const response = await api.get("/papers", adminConfig());
  return response.data;
}

export async function getAdminPaper(paperId) {
  const response = await api.get(`/papers/${paperId}`, adminConfig());
  return response.data;
}

export async function listPaperQuestions(paperId) {
  const response = await api.get(`/papers/${paperId}/questions`, adminConfig());
  return response.data;
}

export async function uploadPaper({ title, subject, year, paperNumber, file }) {
  const form = new FormData();
  form.append("title", title);
  form.append("subject", subject);
  form.append("year", String(year));
  form.append("paper_number", String(paperNumber));
  form.append("file", file);

  const response = await api.post("/papers/upload", form, adminConfig({ timeout: UPLOAD_TIMEOUT }));
  return response.data;
}

/* Only the fields that changed. Any change sends the question back to review. */
export async function updateQuestion(questionId, changes) {
  const response = await api.patch(`/questions/${questionId}`, changes, adminConfig());
  return response.data;
}

export async function addQuestion(paperId, question) {
  const response = await api.post(`/papers/${paperId}/questions`, question, adminConfig());
  return response.data;
}

export async function verifyQuestion(questionId) {
  const response = await api.post(`/questions/${questionId}/verify`, {}, adminConfig());
  return response.data;
}

export async function rejectQuestion(questionId) {
  const response = await api.post(`/questions/${questionId}/reject`, {}, adminConfig());
  return response.data;
}

export async function restoreQuestion(questionId) {
  const response = await api.post(`/questions/${questionId}/restore`, {}, adminConfig());
  return response.data;
}

/* Verify only the selected questions. Questions that fail a check are skipped, with the reason. */
export async function bulkVerifyQuestions(paperId, questionIds) {
  const response = await api.post(
    `/papers/${paperId}/questions/verify`,
    { question_ids: questionIds },
    adminConfig()
  );
  return response.data;
}

/*
  Calculated answers (Python, never AI) to pre-fill the answer keys. Nothing
  is saved: each must be checked against the official mark scheme.
*/
export async function getAnswerSuggestions(paperId) {
  const response = await api.get(`/papers/${paperId}/answer-suggestions`, adminConfig());
  return response.data;
}

/* entries: [{ question_number, accepted_answers, marking_guidance }] */
export async function importMarkSchemes(paperId, entries) {
  const response = await api.put(`/papers/${paperId}/mark-schemes`, { mark_schemes: entries }, adminConfig());
  return response.data;
}

export async function saveMarkScheme(questionId, acceptedAnswers, markingGuidance) {
  const response = await api.put(
    `/questions/${questionId}/mark-scheme`,
    { accepted_answers: acceptedAnswers, marking_guidance: markingGuidance },
    adminConfig()
  );
  return response.data;
}

export async function verifyMarkScheme(questionId) {
  const response = await api.post(`/questions/${questionId}/mark-scheme/verify`, {}, adminConfig());
  return response.data;
}

/* Verify only the answer keys of the selected questions. */
export async function bulkVerifyMarkSchemes(paperId, questionIds) {
  const response = await api.post(
    `/papers/${paperId}/mark-schemes/verify`,
    { question_ids: questionIds },
    adminConfig()
  );
  return response.data;
}

/* The backend checks every rule again and refuses (409) while anything blocks publishing. */
export async function publishPaper(paperId) {
  const response = await api.post(`/papers/${paperId}/publish`, {}, adminConfig());
  return response.data;
}

/*
  Admin images and the original PDF need the token, so an <img src> cannot
  load them directly. This fetches the file and returns a local object URL;
  call URL.revokeObjectURL when it is no longer shown.
*/
export async function fetchAdminFileUrl(path) {
  const response = await api.get(path, adminConfig({ responseType: "blob" }));
  return URL.createObjectURL(response.data);
}

export default api;
