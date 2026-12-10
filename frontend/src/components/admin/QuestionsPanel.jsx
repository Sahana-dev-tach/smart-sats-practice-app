import { useState } from "react";
import { Plus } from "lucide-react";
import {
  addQuestion,
  bulkVerifyQuestions,
  rejectQuestion,
  restoreQuestion,
  updateQuestion,
  verifyQuestion,
} from "../../services/api";
import { plural, questionState } from "../../services/adminReview";
import AddQuestionForm from "./AddQuestionForm";
import BulkActionBar from "./BulkActionBar";
import BulkResultPanel from "./BulkResultPanel";
import ConfirmDialog from "./ConfirmDialog";
import PdfPagePreview from "./PdfPagePreview";
import QuestionReviewRow from "./QuestionReviewRow";

const FILTERS = [
  { key: "all", label: "All" },
  { key: "pending", label: "Pending", states: ["pending"] },
  { key: "blocked", label: "Blocked", states: ["blocked"] },
  { key: "verified", label: "Verified", states: ["verified", "published"] },
  { key: "rejected", label: "Rejected", states: ["rejected"] },
];

/*
  Check every extracted question against the original PDF: correct, reject,
  add or verify them, one at a time or by selecting several.
*/
export default function QuestionsPanel({ paper, questions, run, busy }) {
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState(() => new Set());
  const [expandedId, setExpandedId] = useState(null);
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [bulkResult, setBulkResult] = useState(null);

  const { states } = FILTERS.find((f) => f.key === filter);
  const shown = states ? questions.filter((q) => states.includes(questionState(q))) : questions;

  // Only questions still pending review can be selected; a selection never
  // keeps a question that has changed state since it was ticked.
  const selectableIds = new Set(questions.filter((q) => q.verification_status === "pending_review").map((q) => q.id));
  const selectedIds = [...selected].filter((id) => selectableIds.has(id));
  const shownSelectable = shown.filter((q) => selectableIds.has(q.id));
  const selectedBlocked = questions.filter((q) => selectedIds.includes(q.id) && questionState(q) === "blocked");

  function toggleSelected(id) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function toggleExpanded(question) {
    if (expandedId === question.id) {
      setExpandedId(null);
    } else {
      setExpandedId(question.id);
      if (question.page_number) setPage(question.page_number);
    }
  }

  async function confirmBulkVerify() {
    const result = await run(() => bulkVerifyQuestions(paper.paper_id, selectedIds));
    setConfirming(false);
    if (result) {
      setBulkResult(result);
      setSelected(new Set());
    }
  }

  const label = (q) => `Question ${q.question_number}`;
  const handlers = {
    onSave: (q, changes) => run(() => updateQuestion(q.id, changes), `${label(q)} saved.`),
    onVerify: (q) => run(() => verifyQuestion(q.id), `${label(q)} verified.`),
    onReject: (q) => run(() => rejectQuestion(q.id), `${label(q)} rejected.`),
    onRestore: (q) => run(() => restoreQuestion(q.id), `${label(q)} restored. Check it and verify it again.`),
  };

  async function add(newQuestion) {
    const added = await run(() => addQuestion(paper.paper_id, newQuestion), `Question ${newQuestion.question_number} added.`);
    if (added) setAdding(false);
  }

  return (
    <div className="admin-review-layout">
      <aside className="admin-review-layout__pdf">
        <PdfPagePreview paperId={paper.paper_id} pageCount={paper.page_count} page={page} onPageChange={setPage} />
      </aside>

      <div className="stack admin-review-layout__list">
        <div className="admin-toolbar">
          <div className="admin-filters" role="group" aria-label="Show questions">
            {FILTERS.map(({ key, label: filterLabel, states: filterStates }) => {
              const count = filterStates ? questions.filter((q) => filterStates.includes(questionState(q))).length : questions.length;
              return (
                <button
                  key={key}
                  type="button"
                  className={`admin-chip ${filter === key ? "admin-chip--active" : ""}`}
                  aria-pressed={filter === key}
                  onClick={() => setFilter(key)}
                >
                  {filterLabel} ({count})
                </button>
              );
            })}
          </div>
          {!adding && (
            <button type="button" className="button button--secondary" onClick={() => setAdding(true)}>
              <Plus size={16} aria-hidden="true" />
              Add a missed question
            </button>
          )}
        </div>

        {adding && <AddQuestionForm onAdd={add} onCancel={() => setAdding(false)} busy={busy} />}

        <BulkActionBar
          selectedCount={selectedIds.length}
          selectableCount={shownSelectable.length}
          onSelectAll={() => setSelected(new Set([...selectedIds, ...shownSelectable.map((q) => q.id)]))}
          onClear={() => setSelected(new Set())}
          onVerify={() => setConfirming(true)}
          verifyLabel="Verify selected questions"
          busy={busy}
        />

        {bulkResult && (
          <BulkResultPanel title="Questions verified" result={bulkResult} onDismiss={() => setBulkResult(null)} />
        )}

        {shown.length === 0 ? (
          <p className="admin-card admin-muted">No questions to show.</p>
        ) : (
          <ul className="admin-list">
            {shown.map((question) => (
              <QuestionReviewRow
                key={question.id}
                question={question}
                selected={selectedIds.includes(question.id)}
                onToggleSelected={toggleSelected}
                expanded={expandedId === question.id}
                onToggleExpanded={toggleExpanded}
                busy={busy}
                {...handlers}
              />
            ))}
          </ul>
        )}
      </div>

      {confirming && (
        <ConfirmDialog
          title={`Verify ${plural(selectedIds.length, "question")}?`}
          confirmLabel="Verify"
          onConfirm={confirmBulkVerify}
          onCancel={() => setConfirming(false)}
          busy={busy}
        >
          <p>Only verify questions you have compared with the original PDF.</p>
          {selectedBlocked.length > 0 && (
            <p className="admin-warning-text">
              {plural(selectedBlocked.length, "selected question")} still{" "}
              {selectedBlocked.length === 1 ? "has" : "have"} problems and will be skipped.
            </p>
          )}
          <p className="admin-muted">Verifying does not publish the paper.</p>
        </ConfirmDialog>
      )}
    </div>
  );
}
