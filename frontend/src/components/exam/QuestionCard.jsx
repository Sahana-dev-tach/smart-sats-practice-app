import { PencilLine } from "lucide-react";
import AnswerKeypad from "./AnswerKeypad";
import SaveStatus from "./SaveStatus";

/* One question with a big answer box and keypad. */
export default function QuestionCard({ question, answer, status, onChange, onEnter, disabled }) {
  const inputId = `answer-${question.id}`;

  function handleKeyDown(event) {
    if (event.key === "Enter") {
      event.preventDefault();
      onEnter();
    }
  }

  return (
    <section className="question-card pop-in" aria-labelledby={`question-${question.id}`}>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <span id={`question-${question.id}`} className="badge">
          Question {question.question_number}
        </span>
        <span className="list-card__meta">
          {question.marks} {question.marks === 1 ? "mark" : "marks"}
        </span>
      </div>

      <p className="question-card__text">{question.question_text}</p>

      {question.show_your_method && (
        <p className="message message--info">
          <PencilLine size={22} aria-hidden="true" />
          <span>
            In the real test you can show your working for an extra mark. Here, use paper for your working and
            type your final answer.
          </span>
        </p>
      )}

      <label className="field" htmlFor={inputId}>
        <span className="field__label">Your answer</span>
      </label>
      <input
        id={inputId}
        className="answer-input"
        type="text"
        value={answer}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={handleKeyDown}
        maxLength={200}
        autoComplete="off"
        spellCheck={false}
        disabled={disabled}
      />
      <div className="row" style={{ minHeight: 28 }}>
        <SaveStatus status={status} />
      </div>

      <AnswerKeypad
        onKey={(key) => onChange(answer + key)}
        onDelete={() => onChange(answer.slice(0, -1))}
        disabled={disabled}
      />
    </section>
  );
}
