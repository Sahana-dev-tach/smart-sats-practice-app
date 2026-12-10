import { Navigate, Route, Routes } from "react-router-dom";
import AdminLayout from "./components/admin/AdminLayout";
import AppLayout from "./components/common/AppLayout";
import ExamLayout from "./components/common/ExamLayout";
import RequireStudent from "./components/common/RequireStudent";
import DashboardPage from "./pages/DashboardPage";
import ExamPage from "./pages/ExamPage";
import NotFoundPage from "./pages/NotFoundPage";
import PapersPage from "./pages/PapersPage";
import ProgressPage from "./pages/ProgressPage";
import ResultsPage from "./pages/ResultsPage";
import TutorPage from "./pages/TutorPage";
import WelcomePage from "./pages/WelcomePage";
import AdminPaperReviewPage from "./pages/admin/AdminPaperReviewPage";
import AdminPapersPage from "./pages/admin/AdminPapersPage";

/*
  Every screen of the app and its address.

  /                        welcome and profile selection (no navigation bar)
  /dashboard               progress and practice summaries
  /papers                  choose a paper, timed or untimed
  /exam/:sessionId         the exam itself (distraction-free layout)
  /results/:sessionId      marks, percentage and topic performance
  /tutor                   the AI tutor
  /progress                weak topics and progress over time

  /admin/papers            administrators: every uploaded paper
  /admin/papers/:paperId   administrators: review and publish one paper

  Every children's screen except the welcome screen needs a chosen profile.
  The admin screens need no profile, but ask for the admin token instead.
*/
export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout showNav={false} />}>
        <Route path="/" element={<WelcomePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>

      <Route element={<RequireStudent />}>
        <Route element={<AppLayout />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/papers" element={<PapersPage />} />
          <Route path="/results/:sessionId" element={<ResultsPage />} />
          <Route path="/tutor" element={<TutorPage />} />
          <Route path="/progress" element={<ProgressPage />} />
        </Route>

        <Route element={<ExamLayout />}>
          <Route path="/exam/:sessionId" element={<ExamPage />} />
        </Route>
      </Route>

      <Route path="/admin" element={<AdminLayout />}>
        <Route index element={<Navigate to="/admin/papers" replace />} />
        <Route path="papers" element={<AdminPapersPage />} />
        <Route path="papers/:paperId" element={<AdminPaperReviewPage />} />
      </Route>
    </Routes>
  );
}
