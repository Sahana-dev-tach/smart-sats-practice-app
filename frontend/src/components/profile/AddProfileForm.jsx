import { useState } from "react";
import { UserPlus } from "lucide-react";
import { createStudent, getErrorMessage } from "../../services/api";
import ErrorMessage from "../common/ErrorMessage";

const YEAR_GROUPS = [4, 5, 6];

/*
  Add a new profile: a first name and a year group.
  The backend checks the name too; this just gives quick, friendly hints.
*/
export default function AddProfileForm({ onCreated, onCancel }) {
  const [name, setName] = useState("");
  const [yearGroup, setYearGroup] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (!name.trim()) {
      setError("Please type your first name.");
      return;
    }
    if (!yearGroup) {
      setError("Please choose your year group.");
      return;
    }

    setSaving(true);
    try {
      const student = await createStudent(name.trim(), yearGroup);
      onCreated(student);
    } catch (saveError) {
      setError(
        saveError?.response?.status === 422
          ? "Please use letters only for your name, like Sam or Mary-Jane."
          : getErrorMessage(saveError)
      );
      setSaving(false);
    }
  }

  return (
    <form className="card stack pop-in" onSubmit={handleSubmit}>
      <h2>Add a new profile</h2>

      <label className="field">
        <span className="field__label">Your first name</span>
        <input
          className="field__input"
          type="text"
          value={name}
          onChange={(event) => setName(event.target.value)}
          maxLength={50}
          autoComplete="off"
          autoFocus
        />
        <span className="field__hint">Just your first name. Don't add your surname or anything else.</span>
      </label>

      <fieldset className="field">
        <legend className="field__label">Your year group</legend>
        <div className="choice-row">
          {YEAR_GROUPS.map((year) => (
            <button
              key={year}
              type="button"
              className={yearGroup === year ? "choice choice--selected" : "choice"}
              aria-pressed={yearGroup === year}
              onClick={() => setYearGroup(year)}
            >
              Year {year}
            </button>
          ))}
        </div>
      </fieldset>

      {error && <ErrorMessage message={error} />}

      <div className="row">
        <button type="submit" className="button button--primary" disabled={saving}>
          <UserPlus size={22} aria-hidden="true" />
          {saving ? "Saving..." : "Add profile"}
        </button>
        {onCancel && (
          <button type="button" className="button button--ghost" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
