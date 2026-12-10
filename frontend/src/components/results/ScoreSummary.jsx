import { CircleCheck, CircleMinus, CircleX } from "lucide-react";
import Mascot from "../common/Mascot";
import ProgressBar from "../common/ProgressBar";
import { formatPercentage } from "../../utils/format";

/* A kind word to go with the score. The score itself comes from the backend. */
function encouragement(percentage) {
  if (percentage >= 80) return "Brilliant work!";
  if (percentage >= 50) return "Good effort!";
  return "Well done for finishing!";
}

/* The big score at the top of the results. */
export default function ScoreSummary({ results }) {
  return (
    <section className="hero pop-in">
      <div>
        <span className="badge">{results.paper_title}</span>
        <h1>{encouragement(results.percentage)}</h1>

        <p className="score">
          <span className="score__marks">
            {results.marks_awarded} out of {results.total_marks} marks
          </span>
          <span className="score__percentage">{formatPercentage(results.percentage)}</span>
        </p>
        <ProgressBar
          value={results.marks_awarded}
          max={results.total_marks}
          label={`${results.marks_awarded} out of ${results.total_marks} marks`}
          colour="mint"
        />

        {!results.marking_complete && (
          <p className="message message--info" style={{ marginTop: "var(--space-4)" }}>
            {results.unmarked_marks} {results.unmarked_marks === 1 ? "mark still needs" : "marks still need"} checking
            by an adult, so your score may go up.
          </p>
        )}

        <div className="row" style={{ marginTop: "var(--space-4)" }}>
          <span className="badge badge--mint">
            <CircleCheck size={18} aria-hidden="true" /> {results.correct_count} correct
          </span>
          <span className="badge badge--coral">
            <CircleX size={18} aria-hidden="true" /> {results.incorrect_count} to look at
          </span>
          {results.unanswered_count > 0 && (
            <span className="badge badge--sunny">
              <CircleMinus size={18} aria-hidden="true" /> {results.unanswered_count} left blank
            </span>
          )}
        </div>
      </div>
      <Mascot size={150} floating />
    </section>
  );
}
