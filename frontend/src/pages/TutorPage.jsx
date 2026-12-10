import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { BookOpenCheck, Lightbulb, MessageCircleQuestion, Send, Shuffle } from "lucide-react";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Mascot from "../components/common/Mascot";
import TutorReply from "../components/tutor/TutorReply";
import useApiData from "../hooks/useApiData";
import useStudent from "../hooks/useStudent";
import { getErrorMessage } from "../services/api";
import {
  askOllie,
  explainMistake,
  loadTutorContext,
  moreLikeThis,
  paperFeedback,
  practiceSuggestions,
} from "../services/tutor";

const MAX_MESSAGE_LENGTH = 500;
const QUESTION_NUMBER = /^[0-9]{1,3}[a-z]?$/; // e.g. "5" or "12a", as the backend expects
const TOPIC_NAME = /^[A-Za-z][A-Za-z ,'-]{0,49}$/; // e.g. "Fractions" or "Long division"

/* Chat with Ollie, the AI tutor. Opened from a result, it starts by explaining that question. */
export default function TutorPage() {
  const { student } = useStudent();
  const [searchParams] = useSearchParams();
  const sessionId = searchParams.get("session");
  const rawQuestion = searchParams.get("question");
  const questionNumber = rawQuestion && QUESTION_NUMBER.test(rawQuestion) ? rawQuestion : null;
  const rawTopic = searchParams.get("topic");
  const topic = rawTopic && TOPIC_NAME.test(rawTopic) ? rawTopic : null;

  const { data: context, loading, error, reload } = useApiData(
    () => loadTutorContext(sessionId, student.id),
    [sessionId, student.id]
  );

  const [turns, setTurns] = useState([]); // the conversation, newest last
  const [thinking, setThinking] = useState(false);
  const [askError, setAskError] = useState("");
  const [lastRequest, setLastRequest] = useState(null);
  const [text, setText] = useState("");
  const endOfChat = useRef(null);

  async function run(studentSays, getReply) {
    setLastRequest({ studentSays, getReply });
    setAskError("");
    setThinking(true);
    setTurns((current) => [...current, { from: "student", text: studentSays }]);
    try {
      const reply = await getReply();
      setTurns((current) => [...current, { from: "ollie", reply }]);
    } catch (requestError) {
      setAskError(getErrorMessage(requestError));
    } finally {
      setThinking(false);
    }
  }

  function retry() {
    setTurns((current) => current.slice(0, -1)); // the student's message is added again
    run(lastRequest.studentSays, lastRequest.getReply);
  }

  function handleSubmit(event) {
    event.preventDefault();
    const message = text.trim();
    if (!message || thinking) return;
    setText("");
    run(message, () => askOllie(student.id, message, context?.sessionId ?? null));
  }

  // Opened from a wrong answer (results page) or a topic (progress page): start straight away, once.
  const startedAlready = useRef(false);
  useEffect(() => {
    if (loading || error || startedAlready.current) return;
    if (context && questionNumber) {
      startedAlready.current = true;
      run(`Please explain question ${questionNumber}.`, () => explainMistake(context.sessionId, questionNumber));
    } else if (topic) {
      startedAlready.current = true;
      run(`Help me practise ${topic}.`, () => practiceSuggestions(student.id, topic));
    }
  });

  useEffect(() => {
    endOfChat.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [turns.length, thinking]);

  if (loading) return <LoadingSpinner message="Waking up Ollie..." />;
  if (error) return <ErrorMessage message={error} onRetry={reload} />;

  return (
    <div className="stack">
      <section className="hero pop-in">
        <div>
          <h1>Ask Ollie</h1>
          <p>
            Ollie can explain maths step by step and find you practice questions. Ollie can't change your marks:
            those always come from the official mark scheme.
          </p>
          {context && (
            <span className="badge">
              Talking about: {context.paperTitle}
              {questionNumber && `, question ${questionNumber}`}
            </span>
          )}
        </div>
        <Mascot size={140} floating />
      </section>

      <section className="tutor-chat" aria-label="Conversation with Ollie" aria-live="polite">
        {turns.length === 0 && (
          <div className="tutor-turn tutor-turn--ollie">
            <Mascot size={52} />
            <div className="tutor-bubble">
              Hi {student.name}! What would you like to do? Pick a button below or type a question.
            </div>
          </div>
        )}

        {turns.map((turn, index) =>
          turn.from === "student" ? (
            <div key={index} className="tutor-turn tutor-turn--student pop-in">
              <div className="tutor-bubble tutor-bubble--student">{turn.text}</div>
            </div>
          ) : (
            <TutorReply key={index} reply={turn.reply} />
          )
        )}

        {thinking && <LoadingSpinner message="Ollie is thinking..." />}
        {askError && <ErrorMessage message={askError} onRetry={retry} />}
        <div ref={endOfChat} />
      </section>

      <section className="stack" aria-label="Ask Ollie">
        <div className="row">
          {context && questionNumber && (
            <>
              <button
                type="button"
                className="button button--secondary"
                disabled={thinking}
                onClick={() =>
                  run(`Please explain question ${questionNumber}.`, () =>
                    explainMistake(context.sessionId, questionNumber)
                  )
                }
              >
                <Lightbulb size={20} aria-hidden="true" />
                Explain question {questionNumber}
              </button>
              <button
                type="button"
                className="button button--secondary"
                disabled={thinking}
                onClick={() =>
                  run(`Give me more questions like ${questionNumber}.`, () =>
                    moreLikeThis(context.sessionId, questionNumber)
                  )
                }
              >
                <Shuffle size={20} aria-hidden="true" />
                More like this
              </button>
            </>
          )}
          {context && (
            <button
              type="button"
              className="button button--secondary"
              disabled={thinking}
              onClick={() => run("How did I do on this paper?", () => paperFeedback(context.sessionId))}
            >
              <MessageCircleQuestion size={20} aria-hidden="true" />
              How did I do?
            </button>
          )}
          <button
            type="button"
            className="button button--secondary"
            disabled={thinking}
            onClick={() => run("What should I practise?", () => practiceSuggestions(student.id))}
          >
            <BookOpenCheck size={20} aria-hidden="true" />
            What should I practise?
          </button>
        </div>

        <form className="tutor-form" onSubmit={handleSubmit}>
          <label htmlFor="tutor-message" className="visually-hidden">
            Your question for Ollie
          </label>
          <input
            id="tutor-message"
            className="field__input"
            type="text"
            placeholder="Ask about a maths question..."
            value={text}
            onChange={(event) => setText(event.target.value)}
            maxLength={MAX_MESSAGE_LENGTH}
            autoComplete="off"
            disabled={thinking}
          />
          <button type="submit" className="button button--primary" disabled={thinking || !text.trim()}>
            <Send size={20} aria-hidden="true" />
            Send
          </button>
        </form>
      </section>
    </div>
  );
}
