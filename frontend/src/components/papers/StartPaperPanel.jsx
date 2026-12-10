import { useState } from "react";
import { Play, Smile, Timer } from "lucide-react";
import { createPracticeSession, getErrorMessage } from "../../services/api";
import ErrorMessage from "../common/ErrorMessage";

const TIME_CHOICES = [15, 30, 45];
const DEFAULT_MINUTES = 30;

/*
  Choose timed or untimed, then start the paper.
  The backend creates the session; onStarted receives it.
*/
export default function StartPaperPanel({ paper, studentId, onStarted, onCancel, onConflict }) {
  const [mode, setMode] = useState("untimed");
  const [minutes, setMinutes] = useState(DEFAULT_MINUTES);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");

  async function handleStart() {
    setError("");
    setStarting(true);
    try {
      const session = await createPracticeSession(studentId, paper.paper_id, mode, minutes);
      onStarted(session);
    } catch (startError) {
      if (startError?.response?.status === 409) {
        // For example, this paper was already started on another device.
        setError("This paper can't be started right now. If you've already started it, press Carry on.");
        onConflict();
      } else {
        setError(getErrorMessage(startError));
      }
      setStarting(false);
    }
  }

  return (
    <section className="card stack pop-in" aria-labelledby="start-panel-title">
      <div>
        <h2 id="start-panel-title">How would you like to practise?</h2>
        <p className="list-card__meta">{paper.title}</p>
      </div>

      <div className="mode-grid" role="group" aria-label="Practice mode">
        <button
          type="button"
          className={mode === "untimed" ? "mode-option mode-option--selected" : "mode-option"}
          aria-pressed={mode === "untimed"}
          onClick={() => setMode("untimed")}
        >
          <Smile size={36} aria-hidden="true" />
          <span className="mode-option__title">Untimed</span>
          <span className="mode-option__text">Take your time. There's no clock.</span>
        </button>

        <button
          type="button"
          className={mode === "timed" ? "mode-option mode-option--selected" : "mode-option"}
          aria-pressed={mode === "timed"}
          onClick={() => setMode("timed")}
        >
          <Timer size={36} aria-hidden="true" />
          <span className="mode-option__title">Timed</span>
          <span className="mode-option__text">Practise against the clock, like the real test.</span>
        </button>
      </div>

      {mode === "timed" && (
        <fieldset className="field pop-in">
          <legend className="field__label">How long?</legend>
          <div className="choice-row">
            {TIME_CHOICES.map((choice) => (
              <button
                key={choice}
                type="button"
                className={minutes === choice ? "choice choice--selected" : "choice"}
                aria-pressed={minutes === choice}
                onClick={() => setMinutes(choice)}
              >
                {choice} minutes
              </button>
            ))}
          </div>
          <span className="field__hint">The real KS2 arithmetic paper lasts 30 minutes.</span>
        </fieldset>
      )}

      {error && <ErrorMessage message={error} />}

      <div className="row">
        <button type="button" className="button button--sunny button--large" onClick={handleStart} disabled={starting}>
          <Play size={24} aria-hidden="true" />
          {starting ? "Starting..." : "Start paper"}
        </button>
        <button type="button" className="button button--ghost" onClick={onCancel} disabled={starting}>
          Cancel
        </button>
      </div>
    </section>
  );
}
