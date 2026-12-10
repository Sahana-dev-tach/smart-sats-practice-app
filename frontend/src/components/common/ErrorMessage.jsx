import { CircleAlert, RefreshCw } from "lucide-react";

/* A friendly error, with a "Try again" button when onRetry is given. */
export default function ErrorMessage({ message, onRetry }) {
  return (
    <div className="message message--error" role="alert">
      <CircleAlert size={24} aria-hidden="true" />
      <div className="stack" style={{ gap: "var(--space-3)" }}>
        <span>{message}</span>
        {onRetry && (
          <button type="button" className="button button--secondary" onClick={onRetry}>
            <RefreshCw size={20} aria-hidden="true" />
            Try again
          </button>
        )}
      </div>
    </div>
  );
}
