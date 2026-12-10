import { useState } from "react";
import { Save } from "lucide-react";

/*
  Correct a question from the original PDF. Only changed fields are sent.
  Any change sends a verified question back to review (the backend's rule).
*/
export default function QuestionEditForm({ question, onSave, busy }) {
  const [number, setNumber] = useState(question.question_number);
  const [text, setText] = useState(question.question_text);
  const [marks, setMarks] = useState(question.marks ?? "");

  const changes = {};
  if (number.trim() !== question.question_number) changes.question_number = number.trim();
  if (text.trim() !== question.question_text) changes.question_text = text.trim();
  if (marks !== "" && Number(marks) !== question.marks) changes.marks = Number(marks);

  const hasChanges = Object.keys(changes).length > 0;
  const isValid = number.trim() && text.trim() && (marks === "" || (Number(marks) >= 1 && Number(marks) <= 10));
  const wasChecked = ["verified", "published"].includes(question.verification_status);

  function submit(event) {
    event.preventDefault();
    if (hasChanges && isValid) onSave(changes);
  }

  const id = question.id;
  return (
    <form className="admin-form" onSubmit={submit}>
      <div className="admin-form__row">
        <label className="admin-field admin-field--small" htmlFor={`number-${id}`}>
          <span>Number</span>
          <input id={`number-${id}`} value={number} maxLength={20} onChange={(e) => setNumber(e.target.value)} />
        </label>
        <label className="admin-field admin-field--small" htmlFor={`marks-${id}`}>
          <span>Marks</span>
          <input
            id={`marks-${id}`}
            type="number"
            min={1}
            max={10}
            value={marks}
            onChange={(e) => setMarks(e.target.value)}
          />
        </label>
      </div>
      <label className="admin-field" htmlFor={`text-${id}`}>
        <span>Question text</span>
        <textarea id={`text-${id}`} rows={4} value={text} onChange={(e) => setText(e.target.value)} />
      </label>

      {wasChecked && hasChanges && (
        <p className="admin-warning-text">Saving sends this question back to pending review.</p>
      )}

      <div>
        <button type="submit" className="button button--primary" disabled={!hasChanges || !isValid || busy}>
          <Save size={16} aria-hidden="true" />
          Save changes
        </button>
      </div>
    </form>
  );
}
