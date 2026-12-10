/*
  Everything the progress page shows. Scores and topic results are the
  official ones from the backend; nothing is worked out here.
*/
import { getSessionResults, getStudentWeakTopics, listPracticeSessions } from "./api";

export const HISTORY_SHOWN = 10;

export async function loadProgress(studentId) {
  const [sessions, topicReport] = await Promise.all([
    listPracticeSessions(studentId), // newest first
    getStudentWeakTopics(studentId),
  ]);

  const completed = sessions.filter((session) => session.status === "completed");
  const history = await Promise.all(
    completed.slice(0, HISTORY_SHOWN).map((session) => getSessionResults(session.id))
  );

  return {
    completedCount: completed.length,
    history, // newest first
    topics: topicReport.topics,
    topicsToPractise: topicReport.topics.filter((topic) => topic.needs_improvement),
  };
}
