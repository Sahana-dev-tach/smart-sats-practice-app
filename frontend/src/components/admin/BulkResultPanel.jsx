import { X } from "lucide-react";
import { summariseBulkResult } from "../../services/adminReview";

/* What a bulk verification did, with the reason for every skipped item. */
export default function BulkResultPanel({ title, result, onDismiss }) {
  const skipped = result.results.filter((item) => item.result === "skipped");

  return (
    <section
      className={`admin-result ${skipped.length ? "admin-result--warning" : "admin-result--success"}`}
      role="status"
      aria-label={title}
    >
      <div className="admin-result__header">
        <strong>{title}</strong>
        <span>{summariseBulkResult(result)}</span>
        <button type="button" className="admin-icon-button" onClick={onDismiss} aria-label="Dismiss">
          <X size={18} aria-hidden="true" />
        </button>
      </div>

      {skipped.length > 0 && (
        <>
          <p className="admin-muted">Skipped items were not changed:</p>
          <ul className="admin-result__list">
            {skipped.map((item) => (
              <li key={item.question_id}>
                <strong>{item.question_number ? `Question ${item.question_number}` : "Unknown question"}:</strong>{" "}
                {item.reason}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
