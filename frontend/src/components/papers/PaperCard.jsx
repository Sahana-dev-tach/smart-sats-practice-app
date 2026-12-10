import { Link } from "react-router-dom";
import { BookOpen, Play, RotateCcw } from "lucide-react";

const COLOURS = ["sunny", "mint", "sky", "peach", "purple"];

/* One published paper: what is in it, and a button to start or carry on. */
export default function PaperCard({ paper, colourIndex = 0, onStart }) {
  const colour = COLOURS[colourIndex % COLOURS.length];

  return (
    <article className={`card card--${colour} paper-card pop-in`}>
      <span className="card__icon">
        <BookOpen size={28} aria-hidden="true" />
      </span>
      <h2 className="paper-card__title">{paper.title}</h2>
      <p className="list-card__meta">
        {paper.question_count} questions · {paper.total_marks} marks
      </p>

      {paper.timesCompleted > 0 && (
        <span className="badge badge--mint">
          Done {paper.timesCompleted} {paper.timesCompleted === 1 ? "time" : "times"}
        </span>
      )}

      <div className="paper-card__actions">
        {paper.inProgressSession ? (
          <Link to={`/exam/${paper.inProgressSession.id}`} className="button button--primary button--full">
            <RotateCcw size={22} aria-hidden="true" />
            Carry on
          </Link>
        ) : (
          <button type="button" className="button button--primary button--full" onClick={() => onStart(paper)}>
            <Play size={22} aria-hidden="true" />
            {paper.timesCompleted > 0 ? "Try again" : "Start"}
          </button>
        )}
      </div>
    </article>
  );
}
