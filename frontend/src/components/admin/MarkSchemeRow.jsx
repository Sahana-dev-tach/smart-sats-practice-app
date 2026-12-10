import { useState } from "react";
import { CircleCheck, Pencil, Save } from "lucide-react";
import { markSchemeState, splitLines } from "../../services/adminReview";
import StatusBadge from "./StatusBadge";

/*
  The answer key of one question: check it against the official mark
  scheme, edit it, or select it for bulk verifying. Editing a verified
  answer key sends it back to review (the backend's rule).
*/
export default function MarkSchemeRow({ question, selected, onToggleSelected, onSave, onVerify, busy }) {
  const scheme = question.mark_scheme;
  const state = markSchemeState(question);
  const [editing, setEditing] = useState(false);
  const [answers, setAnswers] = useState("");
  const [guidance, setGuidance] = useState("");
  const label = `Question ${question.question_number}`;

  function startEditing() {
    setAnswers((scheme?.accepted_answers || []).join("\n"));
    setGuidance((scheme?.marking_guidance || []).join("\n"));
    setEditing(true);
  }

  async function save(event) {
    event.preventDefault();
    const saved = await onSave(question, splitLines(answers), splitLines(guidance));
    if (saved) setEditing(false);
  }

  return (
    <li className={`admin-row admin-row--${state === "missing" ? "blocked" : state} ${selected ? "admin-row--selected" : ""}`}>
      <div className="admin-row__main">
        <div className="admin-row__select">
          {state === "pending" && (
            <input
              type="checkbox"
              checked={selected}
              onChange={() => onToggleSelected(question.id)}
              aria-label={`Select answer key for ${label}`}
            />
          )}
        </div>

        <div className="admin-row__body">
          <div className="admin-row__heading">
            <strong>{label}</strong>
            <StatusBadge state={state} />
            <span className="admin-muted">
              {question.marks == null ? "No marks" : `${question.marks} mark${question.marks === 1 ? "" : "s"}`}
            </span>
          </div>
          <p className="admin-row__text admin-row__text--short">{question.question_text}</p>

          {scheme && !editing && (
            <dl className="admin-scheme">
              <dt>Accepted answers</dt>
              <dd>
                {scheme.accepted_answers.map((answer) => (
                  <span key={answer} className="admin-answer">
                    {answer}
                  </span>
                ))}
              </dd>
              {scheme.marking_guidance.length > 0 && (
                <>
                  <dt>Marking guidance</dt>
                  <dd>
                    <ul>
                      {scheme.marking_guidance.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  </dd>
                </>
              )}
            </dl>
          )}

          {editing && (
            <form className="admin-form" onSubmit={save} aria-label={`Edit the answer key for ${label}`}>
              <label className="admin-field">
                <span>Accepted answers (one per line)</span>
                <textarea rows={3} value={answers} onChange={(e) => setAnswers(e.target.value)} />
              </label>
              <label className="admin-field">
                <span>Marking guidance (optional, one per line)</span>
                <textarea rows={3} value={guidance} onChange={(e) => setGuidance(e.target.value)} />
              </label>
              {state === "verified" && (
                <p className="admin-warning-text">Saving sends this answer key back to pending review.</p>
              )}
              <div className="row">
                <button type="submit" className="button button--primary" disabled={splitLines(answers).length === 0 || busy}>
                  <Save size={16} aria-hidden="true" />
                  Save answer key
                </button>
                <button type="button" className="button button--ghost" onClick={() => setEditing(false)}>
                  Cancel
                </button>
              </div>
            </form>
          )}
        </div>

        <div className="admin-row__actions">
          {!editing && (
            <button
              type="button"
              className="button button--secondary"
              onClick={startEditing}
              aria-label={`${scheme ? "Edit" : "Add"} answer key for ${label}`}
            >
              <Pencil size={16} aria-hidden="true" />
              {scheme ? "Edit" : "Add"}
            </button>
          )}
          {state === "pending" && !editing && (
            <button
              type="button"
              className="button button--secondary"
              onClick={() => onVerify(question)}
              disabled={busy}
              aria-label={`Verify answer key for ${label}`}
            >
              <CircleCheck size={16} aria-hidden="true" />
              Verify
            </button>
          )}
        </div>
      </div>
    </li>
  );
}
