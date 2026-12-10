import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ChevronRight, Upload } from "lucide-react";
import ErrorMessage from "../../components/common/ErrorMessage";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import StatusBadge from "../../components/admin/StatusBadge";
import UploadPaperForm from "../../components/admin/UploadPaperForm";
import useApiData from "../../hooks/useApiData";
import { getAdminErrorMessage, listAllPapers } from "../../services/api";
import { plural } from "../../services/adminReview";
import { formatDate } from "../../utils/format";

/* What the list shows about a paper's review, from the backend's counts. */
function paperProgress(paper) {
  const byStatus = paper.questions_by_status;
  const required = paper.question_count - byStatus.rejected;
  return {
    required,
    verified: byStatus.verified + byStatus.published,
    answerKeys: Math.min(paper.mark_schemes_verified, required),
  };
}

/* Every uploaded paper, newest first, with its review status. */
export default function AdminPapersPage() {
  const navigate = useNavigate();
  const { data: papers, loading, error, reload } = useApiData(() => listAllPapers(), [], getAdminErrorMessage);
  const [uploading, setUploading] = useState(false);

  return (
    <div className="stack">
      <div className="admin-page-header">
        <div>
          <h1>Papers</h1>
          <p className="admin-muted">Upload a past paper, check every question and answer key, then publish it.</p>
        </div>
        {!uploading && (
          <button type="button" className="button button--primary" onClick={() => setUploading(true)}>
            <Upload size={16} aria-hidden="true" />
            Upload a paper
          </button>
        )}
      </div>

      {uploading && (
        <UploadPaperForm
          onUploaded={(result) => navigate(`/admin/papers/${result.paper_id}`)}
          onCancel={() => setUploading(false)}
        />
      )}

      {loading && !papers && <LoadingSpinner message="Loading papers..." />}
      {error && <ErrorMessage message={error} onRetry={reload} />}

      {papers && papers.length === 0 && (
        <p className="admin-card admin-muted">No papers have been uploaded yet.</p>
      )}

      {papers && papers.length > 0 && (
        <ul className="admin-paper-list">
          {papers.map((paper) => {
            const progress = paperProgress(paper);
            return (
              <li key={paper.paper_id}>
                <Link to={`/admin/papers/${paper.paper_id}`} className="admin-paper">
                  <div className="admin-paper__title">
                    <strong>{paper.title}</strong>
                    <span className="admin-muted">
                      {paper.subject} · {paper.year} · Paper {paper.paper_number} · Uploaded {formatDate(paper.created_at)}
                    </span>
                  </div>
                  <div className="admin-paper__status">
                    <StatusBadge state={paper.verification_status} />
                    {paper.verification_status !== "published" &&
                      (paper.can_publish ? (
                        <StatusBadge state="verified" label="Ready to publish" />
                      ) : (
                        <StatusBadge state="blocked" label={plural(paper.blocker_count, "blocker")} />
                      ))}
                  </div>
                  <div className="admin-paper__progress admin-muted">
                    <span>
                      {progress.verified} / {progress.required} questions verified
                    </span>
                    <span>
                      {progress.answerKeys} / {progress.required} answer keys verified
                    </span>
                  </div>
                  <ChevronRight size={20} aria-hidden="true" className="admin-paper__chevron" />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
