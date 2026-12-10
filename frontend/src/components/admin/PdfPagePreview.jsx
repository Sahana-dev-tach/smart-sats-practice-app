import { useState } from "react";
import { ChevronLeft, ChevronRight, ExternalLink } from "lucide-react";
import { fetchAdminFileUrl, getAdminErrorMessage } from "../../services/api";
import AdminImage from "./AdminImage";

/*
  A page of the original PDF, the source of truth for every question.
  Opening a question shows its page here; the arrows move between pages.
*/
export default function PdfPagePreview({ paperId, pageCount, page, onPageChange }) {
  const [openError, setOpenError] = useState("");

  async function openFullPdf() {
    setOpenError("");
    try {
      const url = await fetchAdminFileUrl(`/papers/${paperId}/file`);
      window.open(url, "_blank", "noopener");
      // Give the new tab time to load before releasing the file.
      setTimeout(() => URL.revokeObjectURL?.(url), 60000);
    } catch (error) {
      setOpenError(getAdminErrorMessage(error));
    }
  }

  if (!pageCount) {
    return (
      <div className="admin-card admin-pdf">
        <p className="admin-muted">The original PDF file is missing, so its pages cannot be shown.</p>
      </div>
    );
  }

  return (
    <div className="admin-card admin-pdf">
      <div className="admin-pdf__toolbar">
        <button
          type="button"
          className="admin-icon-button"
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          aria-label="Previous page"
        >
          <ChevronLeft size={20} aria-hidden="true" />
        </button>
        <span className="admin-pdf__page">
          Page {page} of {pageCount}
        </span>
        <button
          type="button"
          className="admin-icon-button"
          onClick={() => onPageChange(page + 1)}
          disabled={page >= pageCount}
          aria-label="Next page"
        >
          <ChevronRight size={20} aria-hidden="true" />
        </button>
        <button type="button" className="button button--secondary admin-pdf__open" onClick={openFullPdf}>
          <ExternalLink size={16} aria-hidden="true" />
          Open full PDF
        </button>
      </div>
      {openError && <p className="admin-error-text">{openError}</p>}
      <AdminImage path={`/papers/${paperId}/pages/${page}/image`} alt={`Page ${page} of the original PDF`} />
    </div>
  );
}
