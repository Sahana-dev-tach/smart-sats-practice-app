import { LogOut, Timer } from "lucide-react";
import { formatTimeLeft } from "../../hooks/useCountdown";

const WARNING_SECONDS = 5 * 60;

/* Paper title, the countdown for timed papers, and a way out. */
export default function ExamHeader({ title, secondsLeft, onExit, exiting }) {
  const isTimed = secondsLeft !== null;
  const nearlyOut = isTimed && secondsLeft <= WARNING_SECONDS;

  return (
    <header className="exam-header">
      <h1 className="exam-header__title">{title}</h1>

      {isTimed && (
        <div
          className={nearlyOut ? "exam-timer exam-timer--warning" : "exam-timer"}
          role="timer"
          aria-label={`Time left: ${formatTimeLeft(secondsLeft)}`}
        >
          <Timer size={22} aria-hidden="true" />
          {formatTimeLeft(secondsLeft)}
        </div>
      )}

      <button type="button" className="button button--ghost" onClick={onExit} disabled={exiting}>
        <LogOut size={20} aria-hidden="true" />
        {exiting ? "Saving..." : "Save and exit"}
      </button>
    </header>
  );
}
