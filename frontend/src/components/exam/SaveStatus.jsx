import { Check, CloudOff, LoaderCircle } from "lucide-react";

/* A small label telling the student whether their answer is safely saved. */
export default function SaveStatus({ status }) {
  if (status === "saving" || status === "unsaved") {
    return (
      <span className="save-status" role="status">
        <LoaderCircle size={18} className="spin" aria-hidden="true" />
        Saving...
      </span>
    );
  }
  if (status === "error") {
    return (
      <span className="save-status save-status--error" role="status">
        <CloudOff size={18} aria-hidden="true" />
        Not saved
      </span>
    );
  }
  if (status === "saved") {
    return (
      <span className="save-status save-status--saved" role="status">
        <Check size={18} aria-hidden="true" />
        Saved
      </span>
    );
  }
  return null;
}
