import { CircleCheck } from "lucide-react";

/*
  Select and verify several items at once. Only items the administrator
  ticks are sent; "Select all shown" only ticks items that can be selected.
*/
export default function BulkActionBar({ selectedCount, selectableCount, onSelectAll, onClear, onVerify, verifyLabel, busy }) {
  return (
    <div className="admin-bulk-bar" role="toolbar" aria-label="Bulk actions">
      <span className="admin-bulk-bar__count">{selectedCount} selected</span>
      <button type="button" className="button button--ghost" onClick={onSelectAll} disabled={selectableCount === 0}>
        Select all shown ({selectableCount})
      </button>
      <button type="button" className="button button--ghost" onClick={onClear} disabled={selectedCount === 0}>
        Clear
      </button>
      <button
        type="button"
        className="button button--primary admin-bulk-bar__verify"
        onClick={onVerify}
        disabled={selectedCount === 0 || busy}
      >
        <CircleCheck size={16} aria-hidden="true" />
        {verifyLabel}
      </button>
    </div>
  );
}
