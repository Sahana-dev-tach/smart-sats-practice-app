import { useState } from "react";
import { Upload } from "lucide-react";
import { parseMarkSchemeText, plural } from "../../services/adminReview";
import ConfirmDialog from "./ConfirmDialog";

const EXAMPLE = `1: 71
2: 4992
12a: 3/4; 0.75 | Accept any equivalent fraction`;

/*
  Import the answer keys typed up from the OFFICIAL mark scheme, using the
  existing bulk import. Nothing is generated: every answer comes from the
  administrator. Imported answer keys still need verifying.
*/
export default function MarkSchemeImportForm({ questions, onImport, busy }) {
  const [text, setText] = useState("");
  const [confirming, setConfirming] = useState(false);

  const { entries, errors } = parseMarkSchemeText(text);
  const byNumber = new Map(questions.map((q) => [q.question_number, q]));
  const unknown = entries.filter((e) => !byNumber.has(e.question_number)).map((e) => e.question_number);
  const rejected = entries
    .filter((e) => byNumber.get(e.question_number)?.verification_status === "rejected")
    .map((e) => e.question_number);
  const replacing = entries.filter((e) => byNumber.get(e.question_number)?.mark_scheme).map((e) => e.question_number);
  const canImport = entries.length > 0 && errors.length === 0 && unknown.length === 0 && rejected.length === 0;

  async function confirmImport() {
    const imported = await onImport(entries);
    setConfirming(false);
    if (imported) setText("");
  }

  return (
    <section className="admin-card admin-form" aria-label="Import the official mark scheme">
      <h3 className="admin-subheading">Import from the official mark scheme</h3>
      <p className="admin-muted">
        One question per line: the number, a colon, then the accepted answers separated by <code>;</code>. Add
        marking guidance after <code>|</code>. Copy the answers exactly from the official mark scheme.
      </p>

      <label className="admin-field">
        <span>Answer keys</span>
        <textarea
          rows={6}
          value={text}
          placeholder={EXAMPLE}
          onChange={(e) => setText(e.target.value)}
          spellCheck={false}
          className="admin-monospace"
        />
      </label>

      {(errors.length > 0 || unknown.length > 0 || rejected.length > 0) && (
        <ul className="admin-problems" aria-label="Problems with the answer keys">
          {errors.map((error) => (
            <li key={error}>{error}</li>
          ))}
          {unknown.length > 0 && <li>Not in this paper: question {unknown.join(", ")}.</li>}
          {rejected.length > 0 && (
            <li>Rejected: question {rejected.join(", ")}. Remove these lines, or restore the questions first.</li>
          )}
        </ul>
      )}

      <div>
        <button type="button" className="button button--primary" disabled={!canImport || busy} onClick={() => setConfirming(true)}>
          <Upload size={16} aria-hidden="true" />
          Import {entries.length > 0 ? plural(entries.length, "answer key") : "answer keys"}
        </button>
      </div>

      {confirming && (
        <ConfirmDialog
          title={`Import ${plural(entries.length, "answer key")}?`}
          confirmLabel="Import"
          onConfirm={confirmImport}
          onCancel={() => setConfirming(false)}
          busy={busy}
        >
          <p>Imported answer keys still need to be checked and verified.</p>
          {replacing.length > 0 && (
            <p className="admin-warning-text">
              This replaces the existing answer key for question {replacing.join(", ")}. They will need verifying
              again.
            </p>
          )}
        </ConfirmDialog>
      )}
    </section>
  );
}
