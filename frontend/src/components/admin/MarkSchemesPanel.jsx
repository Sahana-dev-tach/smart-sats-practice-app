import { useState } from "react";
import { bulkVerifyMarkSchemes, importMarkSchemes, saveMarkScheme, verifyMarkScheme } from "../../services/api";
import { isRequired, markSchemeState, plural } from "../../services/adminReview";
import AnswerKeyGrid from "./AnswerKeyGrid";
import BulkActionBar from "./BulkActionBar";
import BulkResultPanel from "./BulkResultPanel";
import ConfirmDialog from "./ConfirmDialog";
import MarkSchemeImportForm from "./MarkSchemeImportForm";
import MarkSchemeRow from "./MarkSchemeRow";

const FILTERS = [
  { key: "all", label: "All" },
  { key: "missing", label: "No answer key" },
  { key: "pending", label: "Pending" },
  { key: "verified", label: "Verified" },
];

/*
  Enter and check the answer key of every question that is not rejected.
  Answers only ever come from the official mark scheme, never from AI.
*/
export default function MarkSchemesPanel({ paper, questions, run, busy }) {
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState(() => new Set());
  const [confirming, setConfirming] = useState(false);
  const [bulkResult, setBulkResult] = useState(null);

  const required = questions.filter(isRequired);
  const shown = filter === "all" ? required : required.filter((q) => markSchemeState(q) === filter);

  // Only answer keys waiting for review can be selected.
  const selectableIds = new Set(required.filter((q) => markSchemeState(q) === "pending").map((q) => q.id));
  const selectedIds = [...selected].filter((id) => selectableIds.has(id));
  const shownSelectable = shown.filter((q) => selectableIds.has(q.id));

  function toggleSelected(id) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function confirmBulkVerify() {
    const result = await run(() => bulkVerifyMarkSchemes(paper.paper_id, selectedIds));
    setConfirming(false);
    if (result) {
      setBulkResult(result);
      setSelected(new Set());
    }
  }

  const importAnswers = (entries) =>
    run(() => importMarkSchemes(paper.paper_id, entries), `${plural(entries.length, "answer key")} imported. Check and verify them below.`);

  const save = (question, answers, guidance) =>
    run(() => saveMarkScheme(question.id, answers, guidance), `Answer key for question ${question.question_number} saved.`);

  const verify = (question) =>
    run(() => verifyMarkScheme(question.id), `Answer key for question ${question.question_number} verified.`);

  return (
    <div className="stack">
      <AnswerKeyGrid paper={paper} questions={questions} run={run} busy={busy} />

      <details className="admin-details">
        <summary>Paste answer keys as text instead</summary>
        <MarkSchemeImportForm questions={questions} onImport={importAnswers} busy={busy} />
      </details>

      <h3 className="admin-subheading">Check and verify the answer keys</h3>

      <div className="admin-filters" role="group" aria-label="Show answer keys">
        {FILTERS.map(({ key, label }) => {
          const count = key === "all" ? required.length : required.filter((q) => markSchemeState(q) === key).length;
          return (
            <button
              key={key}
              type="button"
              className={`admin-chip ${filter === key ? "admin-chip--active" : ""}`}
              aria-pressed={filter === key}
              onClick={() => setFilter(key)}
            >
              {label} ({count})
            </button>
          );
        })}
      </div>

      <BulkActionBar
        selectedCount={selectedIds.length}
        selectableCount={shownSelectable.length}
        onSelectAll={() => setSelected(new Set([...selectedIds, ...shownSelectable.map((q) => q.id)]))}
        onClear={() => setSelected(new Set())}
        onVerify={() => setConfirming(true)}
        verifyLabel="Verify selected answer keys"
        busy={busy}
      />

      {bulkResult && (
        <BulkResultPanel title="Answer keys verified" result={bulkResult} onDismiss={() => setBulkResult(null)} />
      )}

      {shown.length === 0 ? (
        <p className="admin-card admin-muted">No answer keys to show.</p>
      ) : (
        <ul className="admin-list">
          {shown.map((question) => (
            <MarkSchemeRow
              key={question.id}
              question={question}
              selected={selectedIds.includes(question.id)}
              onToggleSelected={toggleSelected}
              onSave={save}
              onVerify={verify}
              busy={busy}
            />
          ))}
        </ul>
      )}

      {confirming && (
        <ConfirmDialog
          title={`Verify ${plural(selectedIds.length, "answer key")}?`}
          confirmLabel="Verify"
          onConfirm={confirmBulkVerify}
          onCancel={() => setConfirming(false)}
          busy={busy}
        >
          <p>Only verify answer keys you have compared with the official mark scheme.</p>
          <p className="admin-muted">Verifying does not publish the paper.</p>
        </ConfirmDialog>
      )}
    </div>
  );
}
