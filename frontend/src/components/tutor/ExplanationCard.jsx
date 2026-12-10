/* Ollie's step-by-step explanation. The question, answers and marks are the official ones. */
export default function ExplanationCard({ explanation }) {
  return (
    <div className="tutor-card stack">
      {explanation.question_text && (
        <div>
          <span className="badge">Question {explanation.question_number}</span>
          <p className="tutor-card__question">{explanation.question_text}</p>
        </div>
      )}

      {(explanation.student_answer !== null || explanation.correct_answers.length > 0) && (
        <dl className="result-card__answers">
          <div>
            <dt>Your answer</dt>
            <dd>{explanation.student_answer ?? "–"}</dd>
          </div>
          {explanation.correct_answers.length > 0 && (
            <div>
              <dt>Correct answer</dt>
              <dd>{explanation.correct_answers.join(" or ")}</dd>
            </div>
          )}
        </dl>
      )}

      {explanation.steps.length > 0 && (
        <ol className="tutor-steps">
          {explanation.steps.map((step, index) => (
            <li key={index}>{step}</li>
          ))}
        </ol>
      )}
    </div>
  );
}
