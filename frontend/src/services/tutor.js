/*
  Talking to Ollie, the AI tutor.

  Every reply is turned into the same shape, so the screen can show any of them:
    { message, blockedReason, explanation, practice, feedback, similar }
  At most one of explanation / practice / feedback / similar is filled in.

  The AI only reads: it can never change a question, answer or mark.
*/
import {
  askTutor,
  explainQuestion,
  getPracticeSession,
  getSessionFeedback,
  getSimilarQuestions,
  suggestPracticeQuestions,
} from "./api";

function reply(message, blockedReason, results = {}) {
  return {
    message,
    blockedReason,
    explanation: null,
    practice: null,
    feedback: null,
    similar: null,
    ...results,
  };
}

export async function askOllie(studentId, text, sessionId) {
  const answer = await askTutor(studentId, text, sessionId);
  return reply(answer.message, answer.blocked_reason, {
    explanation: answer.explanation ?? null,
    practice: answer.practice_questions ?? null,
    feedback: answer.feedback ?? null,
    similar: answer.similar_questions ?? null,
  });
}

export async function explainMistake(sessionId, questionNumber) {
  const explanation = await explainQuestion(sessionId, questionNumber);
  return reply(explanation.message, explanation.blocked_reason, { explanation });
}

export async function moreLikeThis(sessionId, questionNumber) {
  const similar = await getSimilarQuestions(sessionId, questionNumber);
  return reply(similar.message, similar.blocked_reason, { similar });
}

export async function paperFeedback(sessionId) {
  const feedback = await getSessionFeedback(sessionId);
  return reply(feedback.summary, feedback.blocked_reason, { feedback });
}

/* Published questions to practise, optionally on one topic, e.g. "Fractions". */
export async function practiceSuggestions(studentId, topic = null) {
  const message = topic ? `Please give me practice questions on ${topic}.` : null;
  const practice = await suggestPracticeQuestions(studentId, message);
  return reply(practice.message, practice.blocked_reason, { practice });
}

/*
  The finished paper the student wants to talk about (from the results page).
  Returns null unless it is this student's own, submitted paper: Ollie never
  helps during an exam, and never looks at another student's work.
*/
export async function loadTutorContext(sessionId, studentId) {
  if (!sessionId) return null;

  let session;
  try {
    session = await getPracticeSession(sessionId);
  } catch (error) {
    if (error?.response?.status === 404 || error?.response?.status === 422) return null; // no such paper
    throw error;
  }
  if (session.student_id !== studentId || session.status !== "completed") {
    return null;
  }
  return { sessionId: session.id, paperTitle: session.paper_title };
}
