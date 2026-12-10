import { useEffect, useRef } from "react";

/*
  Ask before an action that changes many things at once (bulk verifying,
  importing, publishing). Escape or "Cancel" closes it without doing anything.
*/
export default function ConfirmDialog({ title, children, confirmLabel, onConfirm, onCancel, busy = false }) {
  const cancelButton = useRef(null);

  useEffect(() => {
    cancelButton.current?.focus();

    function onKeyDown(event) {
      if (event.key === "Escape" && !busy) onCancel();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [onCancel, busy]);

  return (
    <div className="admin-dialog__backdrop">
      <div className="admin-dialog" role="dialog" aria-modal="true" aria-labelledby="admin-dialog-title">
        <h2 id="admin-dialog-title">{title}</h2>
        <div className="admin-dialog__body">{children}</div>
        <div className="admin-dialog__actions">
          <button ref={cancelButton} type="button" className="button button--secondary" onClick={onCancel} disabled={busy}>
            Cancel
          </button>
          <button type="button" className="button button--primary" onClick={onConfirm} disabled={busy}>
            {busy ? "Working..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
