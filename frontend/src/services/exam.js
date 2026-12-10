/*
  Everything the exam screen needs to start: the session with its questions,
  and any answers already saved on the server (for example when carrying on).
*/
import { getAnswerSheet, getPracticeSession } from "./api";

export async function loadExam(sessionId) {
  const [session, answerSheet] = await Promise.all([
    getPracticeSession(sessionId),
    getAnswerSheet(sessionId),
  ]);

  // { questionId: "answer text" } for the answers saved so far
  const savedAnswers = {};
  for (const answer of answerSheet.answers) {
    if (answer.answer_text !== null) {
      savedAnswers[answer.question_id] = answer.answer_text;
    }
  }

  return { session, savedAnswers };
}
