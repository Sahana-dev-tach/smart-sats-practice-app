/*
  The papers a student can choose from, with their own progress on each.
*/
import { listPracticeSessions, listPublishedPapers } from "./api";

export async function loadPaperChoices(studentId) {
  const [papers, sessions] = await Promise.all([
    listPublishedPapers(),
    listPracticeSessions(studentId),
  ]);

  return papers.map((paper) => {
    const mySessions = sessions.filter((session) => session.paper_id === paper.paper_id);
    return {
      ...paper,
      // The backend allows only one unfinished session per paper.
      inProgressSession: mySessions.find((session) => session.status === "in_progress") || null,
      timesCompleted: mySessions.filter((session) => session.status === "completed").length,
    };
  });
}
