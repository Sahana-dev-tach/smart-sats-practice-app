import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { BookOpen, House, Sparkles } from "lucide-react";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Mascot from "../components/common/Mascot";
import QuestionResultCard from "../components/results/QuestionResultCard";
import ScoreSummary from "../components/results/ScoreSummary";
import TopicBreakdown from "../components/results/TopicBreakdown";
import useApiData from "../hooks/useApiData";
import useStudent from "../hooks/useStudent";
import { loadResults } from "../services/results";

/* The official results of one finished paper. Nothing here changes a mark. */
export default function ResultsPage() {
  const { sessionId } = useParams();
  const { student } = useStudent();
  const { data, loading, error, reload } = useApiData(() => loadResults(sessionId), [sessionId]);
  const [onlyToLookAt, setOnlyToLookAt] = useState(false);

  if (loading) return <LoadingSpinner message="Adding up your marks..." />;
  if (error) return <ErrorMessage message={error} onRetry={reload} />;

  if (data.studentId !== student.id) {
    return (
      <section className="card stack pop-in" style={{ alignItems: "center", textAlign: "center" }}>
        <Mascot size={120} />
        <h1>These results belong to someone else</h1>
        <Link to="/dashboard" className="button button--primary">
          Back to my dashboard
        </Link>
      </section>
    );
  }

  const { results, topics } = data;
  const shownQuestions = onlyToLookAt
    ? results.questions.filter((question) => question.is_correct === false)
    : results.questions;

  return (
    <div className="stack">
      <ScoreSummary results={results} />

      <TopicBreakdown topics={topics} />

      <section className="stack" aria-labelledby="questions-title">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <h2 id="questions-title" style={{ margin: 0 }}>Question by question</h2>
          <div className="choice-row" role="group" aria-label="Which questions to show">
            <button
              type="button"
              className={onlyToLookAt ? "choice" : "choice choice--selected"}
              aria-pressed={!onlyToLookAt}
              onClick={() => setOnlyToLookAt(false)}
            >
              All
            </button>
            <button
              type="button"
              className={onlyToLookAt ? "choice choice--selected" : "choice"}
              aria-pressed={onlyToLookAt}
              onClick={() => setOnlyToLookAt(true)}
            >
              To look at
            </button>
          </div>
        </div>

        {shownQuestions.length === 0 ? (
          <div className="card row pop-in">
            <Mascot size={72} />
            <p style={{ margin: 0 }}>Nothing to look at. Every answer was right!</p>
          </div>
        ) : (
          <ul className="result-list">
            {shownQuestions.map((question) => (
              <QuestionResultCard key={question.question_id} question={question} sessionId={results.session_id} />
            ))}
          </ul>
        )}
      </section>

      <div className="row">
        <Link to="/papers" className="button button--sunny">
          <BookOpen size={22} aria-hidden="true" />
          Try another paper
        </Link>
        <Link to={`/tutor?session=${results.session_id}`} className="button button--secondary">
          <Sparkles size={22} aria-hidden="true" />
          Ask Ollie about this paper
        </Link>
        <Link to="/dashboard" className="button button--secondary">
          <House size={22} aria-hidden="true" />
          Back to my dashboard
        </Link>
      </div>
    </div>
  );
}
