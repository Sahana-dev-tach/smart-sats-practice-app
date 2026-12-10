import { useState } from "react";
import { Calculator, Save, TriangleAlert } from "lucide-react";
import useApiData from "../../hooks/useApiData";
import { getAdminErrorMessage, getAnswerSuggestions, importMarkSchemes } from "../../services/api";
import { isRequired, markSchemeState, plural } from "../../services/adminReview";
import ConfirmDialog from "./ConfirmDialog";
import StatusBadge from "./StatusBadge";

/* "3/4; 0.75" -> ["3/4", "0.75"] */
function splitAnswers(text) {
  return text
    .split(";")
    .map((item) => item.trim())
    .filter(Boolean);
}

const joinAnswers = (list) => list.join("; ");
const sameList = (a, b) => a.length === b.length && a.every((item, index) => item === b[index]);

/*
  Quick entry for every answer key: one row per question, Tab to move on.

  Questions without an answer key are pre-filled with an answer CALCULATED
  by the backend (Python, never AI). The administrator checks each one
  against the official mark scheme and adds any other accepted forms.
  Saving uses the existing bulk import: every saved key is "pending review"
  until it is verified. Nothing is saved or verified automatically.
*/
export default function AnswerKeyGrid({ paper, questions, run, busy }) {
  const required = questions.filter(isRequired);
  // Ask again whenever a question's text changes, since answers follow from it.
  const textsKey = required.map((q) => `${q.id}:${q.question_text}`).join("|");
  const { data: suggestions, error, reload } = useApiData(
    () => getAnswerSuggestions(paper.paper_id),
    [paper.paper_id, textsKey],
    getAdminErrorMessage
  );
  const [drafts, setDrafts] = useState({});
  const [confirming, setConfirming] = useState(false);

  const suggestionFor = new Map((suggestions || []).map((s) => [s.question_id, s]));

  const rows = required.map((question) => {
    const suggestion = suggestionFor.get(question.id);
    const saved = question.mark_scheme;
    const defaults = saved
      ? { answers: joinAnswers(saved.accepted_answers), guidance: joinAnswers(saved.marking_guidance) }
      : { answers: joinAnswers(suggestion?.accepted_answers || []), guidance: "" };
    const values = { ...defaults, ...drafts[question.id] };
    const answers = splitAnswers(values.answers);
    const guidance = splitAnswers(values.guidance);
    const changed = saved
      ? !sameList(answers, saved.accepted_answers) || !sameList(guidance, saved.marking_guidance)
      : answers.length > 0;

    return { question, suggestion, saved, values, answers, guidance, toSave: changed && answers.length > 0 };
  });

  const toSave = rows.filter((row) => row.toSave);
  const replacing = toSave.filter((row) => row.saved);
  const replacingVerified = replacing.filter((row) => markSchemeState(row.question) === "verified");
  const calculatedCount = toSave.filter((row) => !row.saved && !drafts[row.question.id]?.answers).length;

  function edit(questionId, field, value) {
    setDrafts((current) => ({ ...current, [questionId]: { ...current[questionId], [field]: value } }));
  }

  async function confirmSave() {
    const entries = toSave.map((row) => ({
      question_number: row.question.question_number,
      accepted_answers: row.answers,
      marking_guidance: row.guidance,
    }));
    const saved = await run(
      () => importMarkSchemes(paper.paper_id, entries),
      `${plural(entries.length, "answer key")} saved. Check each against the official mark scheme, then verify.`
    );
    setConfirming(false);
    if (saved) setDrafts({});
  }

  return (
    <section className="admin-card admin-form" aria-label="Answer key quick entry">
      <div className="admin-toolbar">
        <div>
          <h3 className="admin-subheading">Answer keys: quick entry</h3>
          <p className="admin-muted">
            <Calculator size={14} aria-hidden="true" /> Empty answer keys are pre-filled with an answer calculated from
            the question. Check every one against the official mark scheme. Separate other accepted forms with{" "}
            <code>;</code>
          </p>
        </div>
        <button
          type="button"
          className="button button--primary"
          disabled={toSave.length === 0 || busy}
          onClick={() => setConfirming(true)}
        >
          <Save size={16} aria-hidden="true" />
          {toSave.length ? `Save ${plural(toSave.length, "answer key")}` : "Nothing to save"}
        </button>
      </div>

      {error && (
        <p className="admin-error-text">
          Calculated answers are not available: {error}{" "}
          <button type="button" className="button button--ghost" onClick={reload}>
            Try again
          </button>
        </p>
      )}

      <div className="admin-grid" role="table" aria-label="Answer key grid">
        <div className="admin-grid__row admin-grid__row--head" role="row">
          <span role="columnheader">Q</span>
          <span role="columnheader">Question</span>
          <span role="columnheader">Accepted answers</span>
          <span role="columnheader">Marking guidance (optional)</span>
          <span role="columnheader">Status</span>
        </div>

        {rows.map(({ question, suggestion, saved, values, toSave: willSave }) => {
          const label = `Question ${question.question_number}`;
          const usingCalculated = !saved && !drafts[question.id]?.answers && suggestion?.accepted_answers.length > 0;
          const mismatch = saved && suggestion?.saved_key_accepts_calculated === false;

          return (
            <div
              key={question.id}
              className={`admin-grid__row ${willSave ? "admin-grid__row--changed" : ""}`}
              role="row"
            >
              <strong role="cell">{question.question_number}</strong>
              <span role="cell" className="admin-grid__question">
                {question.question_text}
              </span>
              <span role="cell">
                <input
                  className="admin-grid__input"
                  value={values.answers}
                  onChange={(e) => edit(question.id, "answers", e.target.value)}
                  aria-label={`Accepted answers for ${label}`}
                  spellCheck={false}
                />
              </span>
              <span role="cell">
                <input
                  className="admin-grid__input"
                  value={values.guidance}
                  onChange={(e) => edit(question.id, "guidance", e.target.value)}
                  aria-label={`Marking guidance for ${label}`}
                />
              </span>
              <span role="cell" className="admin-grid__status">
                {willSave ? (
                  <StatusBadge state="pending" label={usingCalculated ? "Calculated · not saved" : "Not saved"} />
                ) : saved ? (
                  <StatusBadge state={markSchemeState(question)} />
                ) : (
                  <StatusBadge state="missing" />
                )}
                {!saved && suggestion?.reason && (
                  <span className="admin-muted admin-grid__note">Not calculated: {suggestion.reason}</span>
                )}
                {mismatch && (
                  <span className="admin-warning-text admin-grid__note">
                    <TriangleAlert size={14} aria-hidden="true" /> Saved key does not accept the calculated answer (
                    {joinAnswers(suggestion.accepted_answers)})
                  </span>
                )}
              </span>
            </div>
          );
        })}
      </div>

      {confirming && (
        <ConfirmDialog
          title={`Save ${plural(toSave.length, "answer key")}?`}
          confirmLabel="Save"
          onConfirm={confirmSave}
          onCancel={() => setConfirming(false)}
          busy={busy}
        >
          {calculatedCount > 0 && (
            <p>
              {plural(calculatedCount, "answer")} {calculatedCount === 1 ? "was" : "were"} calculated, not taken from the
              official mark scheme. Check each one before verifying.
            </p>
          )}
          {replacing.length > 0 && (
            <p className="admin-warning-text">
              This replaces {plural(replacing.length, "saved answer key")}
              {replacingVerified.length > 0 ? `, including ${replacingVerified.length} verified` : ""}. They will need
              verifying again.
            </p>
          )}
          <p className="admin-muted">Saved answer keys stay pending until you verify them. Nothing is published.</p>
        </ConfirmDialog>
      )}
    </section>
  );
}
