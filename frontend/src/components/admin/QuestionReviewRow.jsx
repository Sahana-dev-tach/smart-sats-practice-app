import { Ban, ChevronDown, ChevronUp, CircleCheck, RotateCcw, TriangleAlert } from "lucide-react";
import { questionProblems, questionState } from "../../services/adminReview";
import AdminImage from "./AdminImage";
import QuestionEditForm from "./QuestionEditForm";
import StatusBadge from "./StatusBadge";

/*
  One extracted question: select it, open it to compare with the PDF and
  correct it, or verify, reject or restore it.
*/
export default function QuestionReviewRow({
  question,
  selected,
  onToggleSelected,
  expanded,
  onToggleExpanded,
  onSave,
  onVerify,
  onReject,
  onRestore,
  busy,
}) {
  const state = questionState(question);
  const problems = state === "blocked" ? questionProblems(question) : [];
  const selectable = question.verification_status === "pending_review";
  const label = `Question ${question.question_number}`;

  return (
    <li className={`admin-row admin-row--${state} ${selected ? "admin-row--selected" : ""}`}>
      <div className="admin-row__main">
        <div className="admin-row__select">
          {selectable && (
            <input
              type="checkbox"
              checked={selected}
              onChange={() => onToggleSelected(question.id)}
              aria-label={`Select ${label}`}
            />
          )}
        </div>

        <div className="admin-row__body">
          <div className="admin-row__heading">
            <strong>{label}</strong>
            <StatusBadge state={state} />
            <span className="admin-muted">
              {question.marks == null ? "No marks" : `${question.marks} mark${question.marks === 1 ? "" : "s"}`}
              {question.page_number ? ` · Page ${question.page_number}` : ""}
            </span>
            {question.extraction_confidence === "low" && (
              <span className="badge badge--sunny">Low confidence</span>
            )}
          </div>

          <p className="admin-row__text">{question.question_text}</p>

          {problems.length > 0 && (
            <ul className="admin-problems" aria-label={`Problems with ${label}`}>
              {problems.map((problem) => (
                <li key={problem}>
                  <TriangleAlert size={14} aria-hidden="true" /> {problem}
                </li>
              ))}
            </ul>
          )}
          {question.extraction_warnings?.length > 0 && (
            <p className="admin-muted admin-row__warnings">{question.extraction_warnings.join(" ")}</p>
          )}
        </div>

        <div className="admin-row__actions">
          <button
            type="button"
            className="button button--secondary"
            onClick={() => onToggleExpanded(question)}
            aria-expanded={expanded}
            aria-label={`${expanded ? "Close" : "Review"} ${label}`}
          >
            {expanded ? <ChevronUp size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
            {expanded ? "Close" : "Review"}
          </button>
          {question.verification_status === "pending_review" && (
            <button
              type="button"
              className="button button--secondary"
              onClick={() => onVerify(question)}
              disabled={busy}
              aria-label={`Verify ${label}`}
            >
              <CircleCheck size={16} aria-hidden="true" />
              Verify
            </button>
          )}
          {question.verification_status === "rejected" ? (
            <button
              type="button"
              className="button button--secondary"
              onClick={() => onRestore(question)}
              disabled={busy}
              aria-label={`Restore ${label}`}
            >
              <RotateCcw size={16} aria-hidden="true" />
              Restore
            </button>
          ) : (
            <button
              type="button"
              className="button button--ghost admin-danger"
              onClick={() => onReject(question)}
              disabled={busy}
              aria-label={`Reject ${label}`}
            >
              <Ban size={16} aria-hidden="true" />
              Reject
            </button>
          )}
        </div>
      </div>

      {expanded && (
        <div className="admin-row__details">
          <div>
            <h3 className="admin-subheading">As extracted from the PDF</h3>
            {question.page_number ? (
              <AdminImage path={`/questions/${question.id}/image`} alt={`${label} in the original PDF`} />
            ) : (
              <p className="admin-muted">Added by hand, so there is no extracted image.</p>
            )}
            {question.extracted_text && question.extracted_text !== question.question_text && (
              <p className="admin-muted">Originally extracted text: {question.extracted_text}</p>
            )}
          </div>
          <div>
            <h3 className="admin-subheading">Correct the question</h3>
            {/* The key starts the form afresh whenever the saved question changes. */}
            <QuestionEditForm
              key={`${question.question_number}|${question.question_text}|${question.marks}`}
              question={question}
              onSave={(changes) => onSave(question, changes)}
              busy={busy}
            />
          </div>
        </div>
      )}
    </li>
  );
}
