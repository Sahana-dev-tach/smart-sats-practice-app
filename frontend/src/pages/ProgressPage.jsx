import { Link } from "react-router-dom";
import { BookOpen, PartyPopper, Target, Trophy } from "lucide-react";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Mascot from "../components/common/Mascot";
import RecentResultCard from "../components/dashboard/RecentResultCard";
import StatCard from "../components/dashboard/StatCard";
import ScoreChart from "../components/progress/ScoreChart";
import TopicToPractiseCard from "../components/progress/TopicToPractiseCard";
import TopicBreakdown from "../components/results/TopicBreakdown";
import useApiData from "../hooks/useApiData";
import useStudent from "../hooks/useStudent";
import { loadProgress } from "../services/progress";

/* Scores over time, topics to practise and every finished paper. */
export default function ProgressPage() {
  const { student } = useStudent();
  const { data, loading, error, reload } = useApiData(() => loadProgress(student.id), [student.id]);

  return (
    <div className="stack">
      <section className="row">
        <Mascot size={80} />
        <div>
          <h1 style={{ margin: 0 }}>Your progress</h1>
          <p style={{ margin: 0 }}>See how you're getting on and what to practise next.</p>
        </div>
      </section>

      {loading && <LoadingSpinner message="Looking at your progress..." />}
      {error && <ErrorMessage message={error} onRetry={reload} />}

      {data && data.completedCount === 0 && (
        <section className="card stack pop-in" style={{ alignItems: "center", textAlign: "center" }}>
          <Mascot size={110} />
          <h2>Nothing here yet</h2>
          <p>Finish your first paper and your progress will appear here.</p>
          <Link to="/papers" className="button button--sunny button--large">
            <BookOpen size={24} aria-hidden="true" />
            Choose a paper
          </Link>
        </section>
      )}

      {data && data.completedCount > 0 && (
        <>
          <section className="stat-grid">
            <StatCard icon={Trophy} label="Papers completed" value={data.completedCount} colour="sunny" />
            <StatCard icon={Target} label="Topics to practise" value={data.topicsToPractise.length} colour="peach" />
          </section>

          <section className="stack" aria-labelledby="practise-title">
            <h2 id="practise-title" style={{ margin: 0 }}>Topics to practise</h2>
            {data.topicsToPractise.length === 0 ? (
              <div className="card card--mint row pop-in">
                <PartyPopper size={32} aria-hidden="true" />
                <p style={{ margin: 0 }}>No topics need extra practice right now. Keep it up!</p>
              </div>
            ) : (
              <div className="grid">
                {data.topicsToPractise.map((topic) => (
                  <TopicToPractiseCard key={topic.topic_id} topic={topic} />
                ))}
              </div>
            )}
          </section>

          <section className="card stack pop-in" aria-labelledby="scores-title">
            <h2 id="scores-title" style={{ margin: 0 }}>Your scores</h2>
            <ScoreChart history={data.history} />
          </section>

          <TopicBreakdown topics={data.topics} title="All your topics" />

          <section className="stack" aria-labelledby="history-title">
            <h2 id="history-title" style={{ margin: 0 }}>Your papers</h2>
            {data.history.map((result) => (
              <RecentResultCard key={result.session_id} result={result} />
            ))}
          </section>
        </>
      )}
    </div>
  );
}
