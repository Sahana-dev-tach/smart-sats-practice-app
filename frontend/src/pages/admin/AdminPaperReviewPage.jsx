import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import ErrorMessage from "../../components/common/ErrorMessage";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import MarkSchemesPanel from "../../components/admin/MarkSchemesPanel";
import PublishPanel from "../../components/admin/PublishPanel";
import QuestionsPanel from "../../components/admin/QuestionsPanel";
import ReviewProgress from "../../components/admin/ReviewProgress";
import StatusBadge from "../../components/admin/StatusBadge";
import useApiData from "../../hooks/useApiData";
import { getAdminErrorMessage } from "../../services/api";
import { loadPaperReview, reviewCounts, sortQuestions } from "../../services/adminReview";

const TABS = [
  { key: "questions", label: "Questions" },
  { key: "mark-schemes", label: "Mark schemes" },
  { key: "publish", label: "Publish" },
];

/*
  Review one paper: check its questions against the PDF, enter and check
  the answer keys, then publish. After every change the paper is loaded
  again, so the screen always shows what the backend has saved.
*/
export default function AdminPaperReviewPage() {
  const { paperId } = useParams();
  const { data, loading, error, reload } = useApiData(() => loadPaperReview(paperId), [paperId], getAdminErrorMessage);
  const [tab, setTab] = useState("questions");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");

  /*
    Run one change: show it is working, then the outcome, then reload.
    Returns the backend's reply, or null if the change failed.
  */
  async function run(action, successMessage = "") {
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const result = await action();
      setNotice(successMessage);
      reload();
      return result;
    } catch (changeError) {
      setActionError(getAdminErrorMessage(changeError));
      return null;
    } finally {
      setBusy(false);
    }
  }

  if (!data) {
    return (
      <div className="stack">
        <Link to="/admin/papers" className="admin-back">
          <ArrowLeft size={16} aria-hidden="true" /> All papers
        </Link>
        {loading && <LoadingSpinner message="Loading the paper..." />}
        {error && <ErrorMessage message={error} onRetry={reload} />}
      </div>
    );
  }

  const { paper } = data;
  const questions = sortQuestions(data.questions);
  const counts = reviewCounts(questions);

  return (
    <div className="stack">
      <Link to="/admin/papers" className="admin-back">
        <ArrowLeft size={16} aria-hidden="true" /> All papers
      </Link>

      <header className="admin-page-header">
        <div>
          <div className="row">
            <h1>{paper.title}</h1>
            <StatusBadge state={paper.verification_status} />
          </div>
          <p className="admin-muted">
            {paper.subject} · {paper.year} · Paper {paper.paper_number}
            {paper.page_count ? ` · ${paper.page_count} pages` : ""}
          </p>
        </div>
        <ReviewProgress counts={counts} />
      </header>

      <div className="admin-tabs" role="tablist" aria-label="Review steps">
        {TABS.map(({ key, label }) => (
          <button
            key={key}
            type="button"
            role="tab"
            id={`tab-${key}`}
            aria-selected={tab === key}
            aria-controls={`panel-${key}`}
            className={`admin-tab ${tab === key ? "admin-tab--active" : ""}`}
            onClick={() => setTab(key)}
          >
            {label}
            {key === "publish" && paper.blockers.length > 0 && (
              <span className="admin-tab__count">{paper.blockers.length}</span>
            )}
          </button>
        ))}
      </div>

      <div className="admin-live" aria-live="polite">
        {notice && <p className="message message--info">{notice}</p>}
      </div>
      {actionError && <ErrorMessage message={actionError} />}

      <section role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "questions" && <QuestionsPanel paper={paper} questions={questions} run={run} busy={busy} />}
        {tab === "mark-schemes" && <MarkSchemesPanel paper={paper} questions={questions} run={run} busy={busy} />}
        {tab === "publish" && (
          <PublishPanel
            paper={paper}
            counts={counts}
            onPublished={(result) => {
              setNotice(`Published: ${result.questions_published} questions are ready for practice.`);
              reload();
            }}
          />
        )}
      </section>
    </div>
  );
}
