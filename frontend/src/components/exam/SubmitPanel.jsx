import { ArrowLeft, Send } from "lucide-react";
import ErrorMessage from "../common/ErrorMessage";
import Mascot from "../common/Mascot";

/*
  "Ready to finish?" Shows what is still blank before the student submits.
  Once submitted, answers are locked and marked by the backend.
*/
export default function SubmitPanel({ questionCount, unanswered, submitting, error, onSubmit, onGoTo, onBack }) {
  const answeredCount = questionCount - unanswered.length;

  return (
    <section className="card stack pop-in" aria-labelledby="submit-title">
      <div className="row">
        <Mascot size={90} />
        <div>
          <h2 id="submit-title" style={{ margin: 0 }}>Ready to finish?</h2>
          <p style={{ margin: 0 }}>
            You've answered {answeredCount} out of {questionCount} questions.
          </p>
        </div>
      </div>

      {unanswered.length > 0 && (
        <div className="message message--info stack" style={{ gap: "var(--space-3)" }}>
          <span>
            {unanswered.length === 1 ? "This question is" : "These questions are"} still blank. Have a go, or tap
            a number to check it:
          </span>
          <div className="row">
            {unanswered.map(({ question, index }) => (
              <button key={question.id} type="button" className="choice" onClick={() => onGoTo(index)}>
                {question.question_number}
              </button>
            ))}
          </div>
        </div>
      )}

      <p style={{ margin: 0 }}>Once you submit, you can't change your answers.</p>

      {error && <ErrorMessage message={error} />}

      <div className="row">
        <button type="button" className="button button--sunny button--large" onClick={onSubmit} disabled={submitting}>
          <Send size={22} aria-hidden="true" />
          {submitting ? "Submitting..." : "Submit my answers"}
        </button>
        <button type="button" className="button button--ghost" onClick={onBack} disabled={submitting}>
          <ArrowLeft size={22} aria-hidden="true" />
          Keep going
        </button>
      </div>
    </section>
  );
}
