/*
  Everything the results screen shows. All marks, percentages and topic
  scores are the official ones worked out by the backend.
*/
import { getPracticeSession, getSessionResults, getSessionWeakTopics } from "./api";

export async function loadResults(sessionId) {
  const [session, results, topicReport] = await Promise.all([
    getPracticeSession(sessionId), // tells us whose paper this is
    getSessionResults(sessionId),
    getSessionWeakTopics(sessionId),
  ]);

  return {
    studentId: session.student_id,
    results,
    topics: topicReport.topics,
  };
}
