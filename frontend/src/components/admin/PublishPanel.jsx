import { useState } from "react";
import { CircleCheck, CircleX, Globe } from "lucide-react";
import { getAdminErrorMessage, getPublishBlockers, publishPaper } from "../../services/api";
import { plural } from "../../services/adminReview";
import ConfirmDialog from "./ConfirmDialog";

/*
  Everything that must pass before students can practise the paper. The
  checklist and blockers come from the backend, which checks every rule
  again when "Publish" is pressed: it remains the final authority.
*/
export default function PublishPanel({ paper, counts, onPublished }) {
  const [confirming, setConfirming] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [refusal, setRefusal] = useState(null);

  const isPublished = paper.verification_status === "published";
  const checks = [
    { label: "The paper has questions to publish", passed: counts.required > 0 },
    {
      label: `Every question is verified or rejected (${counts.questionsVerified} / ${counts.required} verified)`,
      passed: counts.required > 0 && counts.questionsVerified === counts.required,
    },
    {
      label: `Every question has an answer key (${counts.answerKeysEntered} / ${counts.required})`,
      passed: counts.required > 0 && counts.answerKeysEntered === counts.required,
    },
    {
      label: `Every answer key is verified (${counts.answerKeysVerified} / ${counts.required})`,
      passed: counts.required > 0 && counts.answerKeysVerified === counts.required,
    },
  ];

  async function confirmPublish() {
    setPublishing(true);
    setRefusal(null);
    try {
      const result = await publishPaper(paper.paper_id);
      onPublished(result);
    } catch (error) {
      setRefusal({ message: getAdminErrorMessage(error), blockers: getPublishBlockers(error) });
    } finally {
      setPublishing(false);
      setConfirming(false);
    }
  }

  return (
    <div className="stack">
      <section className="admin-card" aria-labelledby="checklist-heading">
        <h2 id="checklist-heading">Publishing checklist</h2>
        <ul className="admin-checklist">
          {checks.map(({ label, passed }) => (
            <li key={label} className={passed ? "admin-checklist__pass" : "admin-checklist__fail"}>
              {passed ? <CircleCheck size={18} aria-hidden="true" /> : <CircleX size={18} aria-hidden="true" />}
              <span>{label}</span>
              <span className="visually-hidden">{passed ? "(done)" : "(not done)"}</span>
            </li>
          ))}
        </ul>
      </section>

      {paper.blockers.length > 0 && (
        <section className="admin-card admin-card--warning" aria-labelledby="blockers-heading">
          <h2 id="blockers-heading">Still blocking publishing ({paper.blockers.length})</h2>
          <ul className="admin-blockers">
            {paper.blockers.map((blocker) => (
              <li key={blocker}>{blocker}</li>
            ))}
          </ul>
        </section>
      )}

      {refusal && (
        <section className="message message--error" role="alert">
          <div>
            <strong>{refusal.message}</strong>
            {refusal.blockers.length > 0 && (
              <ul className="admin-blockers">
                {refusal.blockers.map((blocker) => (
                  <li key={blocker}>{blocker}</li>
                ))}
              </ul>
            )}
          </div>
        </section>
      )}

      <section className="admin-card">
        {isPublished ? (
          <p className="admin-success-text">
            <Globe size={18} aria-hidden="true" /> This paper is published. Any change to its questions or answer keys
            takes it out of practice until it is published again.
          </p>
        ) : (
          <>
            <p>
              {paper.can_publish
                ? "Everything has been checked. Publishing lets students practise this paper."
                : "Publishing is available once nothing is blocking it."}
            </p>
            <button
              type="button"
              className="button button--primary"
              disabled={!paper.can_publish || publishing}
              onClick={() => setConfirming(true)}
            >
              <Globe size={16} aria-hidden="true" />
              Publish paper
            </button>
          </>
        )}
        {paper.licence && (
          <p className="admin-muted admin-licence">
            {paper.licence}
            {paper.attribution ? ` · ${paper.attribution}` : ""}
          </p>
        )}
      </section>

      {confirming && (
        <ConfirmDialog
          title="Publish this paper?"
          confirmLabel="Publish"
          onConfirm={confirmPublish}
          onCancel={() => setConfirming(false)}
          busy={publishing}
        >
          <p>
            Students will be able to practise “{paper.title}” straight away: {plural(counts.required, "question")}, marked
            with the verified answer keys.
          </p>
        </ConfirmDialog>
      )}
    </div>
  );
}
