import { Link } from "react-router-dom";
import { BookOpen, Clock, Sparkles, Target, TrendingUp, Trophy } from "lucide-react";
import RecentResultCard from "../components/dashboard/RecentResultCard";
import StatCard from "../components/dashboard/StatCard";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Mascot from "../components/common/Mascot";
import useApiData from "../hooks/useApiData";
import useStudent from "../hooks/useStudent";
import { loadDashboard } from "../services/dashboard";
import { formatPercentage } from "../utils/format";

/* The student's home: progress, papers to carry on, recent results and topics to practise. */
export default function DashboardPage() {
  const { student } = useStudent();
  const { data, loading, error, reload } = useApiData(() => loadDashboard(student.id), [student.id]);

  const latest = data?.recentResults[0];

  return (
    <div className="stack">
      <section className="hero pop-in">
        <div>
          <span className="badge">Year {student.year_group}</span>
          <h1>Hi, {student.name}!</h1>
          <p>Ready for some maths? Pick a paper and show what you can do.</p>
          <Link to="/papers" className="button button--sunny button--large">
            <BookOpen size={24} aria-hidden="true" />
            Start a paper
          </Link>
        </div>
        <Mascot size={150} floating />
      </section>

      {loading && <LoadingSpinner message="Loading your progress..." />}
      {error && <ErrorMessage message={error} onRetry={reload} />}

      {data && (
        <>
          {data.inProgress.map((session) => (
            <section key={session.id} className="card card--sky row pop-in" style={{ justifyContent: "space-between" }}>
              <div className="row">
                <span className="card__icon" style={{ margin: 0 }}>
                  <Clock size={28} aria-hidden="true" />
                </span>
                <div>
                  <h2 style={{ margin: 0 }}>Carry on where you left off</h2>
                  <span className="list-card__meta">{session.paper_title}</span>
                </div>
              </div>
              <Link to={`/exam/${session.id}`} className="button button--primary">
                Carry on
              </Link>
            </section>
          ))}

          <section className="stat-grid">
            <StatCard icon={Trophy} label="Papers completed" value={data.completedCount} colour="sunny" />
            <StatCard
              icon={Target}
              label="Latest score"
              value={latest?.marking_complete ? formatPercentage(latest.percentage) : "–"}
              colour="mint"
            />
            <StatCard icon={TrendingUp} label="Topics to practise" value={data.weakTopics.length} colour="peach" />
          </section>

          <section className="stack">
            <h2>Recent results</h2>
            {data.recentResults.length === 0 ? (
              <div className="card row pop-in">
                <Mascot size={72} />
                <p style={{ margin: 0 }}>You haven't finished a paper yet. Your results will appear here.</p>
              </div>
            ) : (
              data.recentResults.map((result) => <RecentResultCard key={result.session_id} result={result} />)
            )}
          </section>

          <section className="grid">
            <div className="card card--peach pop-in">
              <h2>Topics to practise</h2>
              {data.weakTopics.length === 0 ? (
                <p>Nothing yet. Finish some papers and we'll show you what to practise next.</p>
              ) : (
                <div className="row" style={{ marginBottom: "var(--space-4)" }}>
                  {data.weakTopics.map((topic) => (
                    <span key={topic} className="badge badge--coral">{topic}</span>
                  ))}
                </div>
              )}
              <Link to="/progress" className="button button--secondary">
                See my progress
              </Link>
            </div>

            <div className="card card--sky pop-in">
              <h2>Stuck on something?</h2>
              <p>Ask Ollie, your AI tutor, to explain a question or give you more practice.</p>
              <Link to="/tutor" className="button button--secondary">
                <Sparkles size={22} aria-hidden="true" />
                Ask the AI tutor
              </Link>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
