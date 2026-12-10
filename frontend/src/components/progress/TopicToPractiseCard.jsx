import { Link } from "react-router-dom";
import { Sparkles } from "lucide-react";
import ProgressBar from "../common/ProgressBar";
import { formatPercentage } from "../../utils/format";

/* A topic the backend says needs more practice, with a way to practise it. */
export default function TopicToPractiseCard({ topic }) {
  return (
    <article className="card card--peach stack pop-in" style={{ gap: "var(--space-3)" }}>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h3 style={{ margin: 0 }}>{topic.topic_name}</h3>
        <span className="badge badge--coral">{formatPercentage(topic.percentage)}</span>
      </div>
      <ProgressBar
        value={topic.marks_awarded}
        max={topic.marks_available}
        label={`${topic.topic_name}: ${topic.marks_awarded} out of ${topic.marks_available} marks`}
      />
      <span className="list-card__meta">
        {topic.marks_awarded} out of {topic.marks_available} marks so far
      </span>
      <Link to={`/tutor?topic=${encodeURIComponent(topic.topic_name)}`} className="button button--primary">
        <Sparkles size={20} aria-hidden="true" />
        Practise with Ollie
      </Link>
    </article>
  );
}
