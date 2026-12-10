import { useState } from "react";
import { Eye } from "lucide-react";

/*
  New practice questions written by the AI. Each answer was checked by
  Python on the server. They are just for practice and are never marked.
*/
export default function GeneratedQuestions({ questions }) {
  const [shown, setShown] = useState({}); // which answers have been revealed

  return (
    <ol className="tutor-practice">
      {questions.map((question, index) => (
        <li key={index} className="tutor-practice__item">
          <span className="tutor-card__question">{question.question_text}</span>
          {shown[index] ? (
            <span className="badge badge--mint">Answer: {question.answer}</span>
          ) : (
            <button
              type="button"
              className="button button--ghost"
              onClick={() => setShown((current) => ({ ...current, [index]: true }))}
            >
              <Eye size={20} aria-hidden="true" />
              Show answer
            </button>
          )}
        </li>
      ))}
    </ol>
  );
}
