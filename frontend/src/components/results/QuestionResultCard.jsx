import { Link } from "react-router-dom";
import { CircleCheck, CircleHelp, CircleX, Sparkles } from "lucide-react";

/* Which icon and words to show for a question's official result. */
function resultLabel(question) {
  if (question.is_correct === true) return { icon: CircleCheck, text: "Correct", tone: "correct" };
  if (question.is_correct === null) return { icon: CircleHelp, text: "Waiting to be marked", tone: "waiting" };
  if (question.answer_text === null) return { icon: CircleX, text: "Left blank", tone: "wrong" };
  return { icon: CircleX, text: "Not quite", tone: "wrong" };
}

/* One question: the student's answer, the official answer and the marks. */
export default function QuestionResultCard({ question, sessionId }) {
  const label = resultLabel(question);
  const Icon = label.icon;

  return (
    <li className={`result-card result-card--${label.tone}`}>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <span className="badge">Question {question.question_number}</span>
        <span className="result-card__label">
          <Icon size={22} aria-hidden="true" />
          {label.text}
        </span>
      </div>

      <p className="result-card__question">{question.question_text}</p>

      <dl className="result-card__answers">
        <div>
          <dt>Your answer</dt>
          <dd>{question.answer_text ?? "–"}</dd>
        </div>
        {question.is_correct !== true && question.accepted_answers.length > 0 && (
          <div>
            <dt>Correct answer</dt>
            <dd>{question.accepted_answers.join(" or ")}</dd>
          </div>
        )}
        <div>
          <dt>Marks</dt>
          <dd>
            {question.marks_awarded ?? "?"} out of {question.marks_available}
          </dd>
        </div>
      </dl>

      {question.notes.map((note) => (
        <p key={note} className="list-card__meta" style={{ margin: 0 }}>
          {note}
        </p>
      ))}

      {label.tone === "wrong" && (
        <Link
          to={`/tutor?session=${sessionId}&question=${encodeURIComponent(question.question_number)}`}
          className="button button--secondary"
          style={{ alignSelf: "flex-start" }}
        >
          <Sparkles size={20} aria-hidden="true" />
          Ask Ollie to explain
        </Link>
      )}
    </li>
  );
}
