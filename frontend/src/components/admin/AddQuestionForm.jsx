import { useState } from "react";
import { Plus } from "lucide-react";

/* Type in a question the extractor missed, from the original PDF. It still needs verifying. */
export default function AddQuestionForm({ onAdd, onCancel, busy }) {
  const [number, setNumber] = useState("");
  const [text, setText] = useState("");
  const [marks, setMarks] = useState("1");
  const [page, setPage] = useState("");

  const isValid = number.trim() && text.trim() && Number(marks) >= 1 && Number(marks) <= 10;

  function submit(event) {
    event.preventDefault();
    if (!isValid) return;
    onAdd({
      question_number: number.trim(),
      question_text: text.trim(),
      marks: Number(marks),
      page_number: page ? Number(page) : null,
    });
  }

  return (
    <form className="admin-card admin-form" onSubmit={submit} aria-label="Add a missed question">
      <h3 className="admin-subheading">Add a missed question</h3>
      <div className="admin-form__row">
        <label className="admin-field admin-field--small">
          <span>Number</span>
          <input value={number} maxLength={20} onChange={(e) => setNumber(e.target.value)} required />
        </label>
        <label className="admin-field admin-field--small">
          <span>Marks</span>
          <input type="number" min={1} max={10} value={marks} onChange={(e) => setMarks(e.target.value)} required />
        </label>
        <label className="admin-field admin-field--small">
          <span>Page (optional)</span>
          <input type="number" min={1} value={page} onChange={(e) => setPage(e.target.value)} />
        </label>
      </div>
      <label className="admin-field">
        <span>Question text</span>
        <textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} required />
      </label>
      <div className="row">
        <button type="submit" className="button button--primary" disabled={!isValid || busy}>
          <Plus size={16} aria-hidden="true" />
          Add question
        </button>
        <button type="button" className="button button--ghost" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
