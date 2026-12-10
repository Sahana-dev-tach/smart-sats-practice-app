import ProgressBar from "../common/ProgressBar";
import { formatPercentage } from "../../utils/format";

/* How the student did in each topic (worked out by the backend). */
export default function TopicBreakdown({ topics, title = "How you did in each topic" }) {
  if (topics.length === 0) {
    return null; // the paper's questions have no topics yet
  }

  return (
    <section className="card stack pop-in" aria-labelledby="topics-title">
      <h2 id="topics-title" style={{ margin: 0 }}>{title}</h2>
      <ul className="topic-list">
        {topics.map((topic) => (
          <li key={topic.topic_id} className="topic-list__item">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <span className="topic-list__name">{topic.topic_name}</span>
              <span className="row" style={{ gap: "var(--space-2)" }}>
                {topic.needs_improvement && <span className="badge badge--coral">Practise this</span>}
                <span className="list-card__meta">
                  {topic.marks_awarded}/{topic.marks_available} · {formatPercentage(topic.percentage)}
                </span>
              </span>
            </div>
            <ProgressBar
              value={topic.marks_awarded}
              max={topic.marks_available}
              label={`${topic.topic_name}: ${topic.marks_awarded} out of ${topic.marks_available} marks`}
              colour={topic.needs_improvement ? "purple" : "mint"}
            />
          </li>
        ))}
      </ul>
    </section>
  );
}
