import { formatPercentage } from "../../utils/format";

/* Ollie's feedback on a finished paper. The score shown is the official one. */
export default function FeedbackCard({ feedback }) {
  return (
    <div className="tutor-card stack">
      {feedback.marks_awarded !== null && (
        <p className="badge badge--mint" style={{ alignSelf: "flex-start" }}>
          {feedback.marks_awarded} out of {feedback.total_marks} marks
          {feedback.percentage !== null && ` · ${formatPercentage(feedback.percentage)}`}
        </p>
      )}

      {feedback.strengths.length > 0 && (
        <div>
          <h3>What went well</h3>
          <ul>
            {feedback.strengths.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {feedback.mistakes.length > 0 && (
        <div>
          <h3>Things to look at</h3>
          <ul>
            {feedback.mistakes.map((mistake) => (
              <li key={mistake.question_number}>
                <strong>Question {mistake.question_number}:</strong> {mistake.note}
              </li>
            ))}
          </ul>
        </div>
      )}

      {feedback.next_steps.length > 0 && (
        <div>
          <h3>What to do next</h3>
          <ul>
            {feedback.next_steps.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
