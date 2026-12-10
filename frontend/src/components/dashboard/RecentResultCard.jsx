import { Link } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import { formatDate, formatPercentage } from "../../utils/format";
import ProgressBar from "../common/ProgressBar";

/* One finished paper with its official score. Opens the full results. */
export default function RecentResultCard({ result }) {
  return (
    <Link to={`/results/${result.session_id}`} className="list-card pop-in">
      <div className="list-card__body">
        <span className="list-card__title">{result.paper_title}</span>
        <span className="list-card__meta">{formatDate(result.completed_at)}</span>
        <ProgressBar
          value={result.marks_awarded}
          max={result.total_marks}
          label={`${result.marks_awarded} out of ${result.total_marks} marks`}
          colour="mint"
        />
        <span className="list-card__meta">
          {result.marks_awarded} out of {result.total_marks} marks
          {!result.marking_complete && " so far"}
        </span>
      </div>
      <div className="list-card__end">
        {result.marking_complete ? (
          <span className="badge badge--mint">{formatPercentage(result.percentage)}</span>
        ) : (
          <span className="badge badge--sunny">Being marked</span>
        )}
        <ChevronRight size={24} aria-hidden="true" />
      </div>
    </Link>
  );
}
