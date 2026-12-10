import { ShieldCheck } from "lucide-react";
import Mascot from "../common/Mascot";
import ExplanationCard from "./ExplanationCard";
import FeedbackCard from "./FeedbackCard";
import GeneratedQuestions from "./GeneratedQuestions";

/* One reply from Ollie: a message, plus an explanation, questions or feedback. */
export default function TutorReply({ reply }) {
  return (
    <div className="tutor-turn tutor-turn--ollie pop-in">
      <Mascot size={52} />
      <div className="tutor-bubble stack">
        {reply.blockedReason ? (
          // The backend's guardrails refused the request; its message explains why kindly.
          <p className="message message--info" style={{ margin: 0 }}>
            <ShieldCheck size={22} aria-hidden="true" />
            <span>{reply.message}</span>
          </p>
        ) : (
          reply.message && <p style={{ margin: 0 }}>{reply.message}</p>
        )}

        {reply.explanation && <ExplanationCard explanation={reply.explanation} />}
        {reply.feedback && <FeedbackCard feedback={reply.feedback} />}
        {reply.similar?.questions.length > 0 && <GeneratedQuestions questions={reply.similar.questions} />}

        {reply.practice?.questions.length > 0 && (
          <ol className="tutor-practice">
            {reply.practice.questions.map((question) => (
              <li key={question.id} className="tutor-practice__item">
                <span className="tutor-card__question">{question.question_text}</span>
                <span className="list-card__meta">
                  {question.topics.join(", ")} · {question.marks} {question.marks === 1 ? "mark" : "marks"}
                </span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
