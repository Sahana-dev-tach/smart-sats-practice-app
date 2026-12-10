/*
  Everything the dashboard shows, gathered from existing API calls.
  Marks and percentages are the official ones from the backend.
*/
import { getSessionResults, getStudentWeakTopics, listPracticeSessions } from "./api";

const RECENT_RESULTS_SHOWN = 3;

export async function loadDashboard(studentId) {
  const [sessions, topicReport] = await Promise.all([
    listPracticeSessions(studentId), // newest first
    getStudentWeakTopics(studentId),
  ]);

  const inProgress = sessions.filter((session) => session.status === "in_progress");
  const completed = sessions.filter((session) => session.status === "completed");
  const recentResults = await Promise.all(
    completed.slice(0, RECENT_RESULTS_SHOWN).map((session) => getSessionResults(session.id))
  );

  return {
    inProgress,
    completedCount: completed.length,
    recentResults,
    weakTopics: topicReport.weak_topics,
  };
}
