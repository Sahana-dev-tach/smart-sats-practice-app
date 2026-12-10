import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, Flag, RefreshCw } from "lucide-react";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Mascot from "../components/common/Mascot";
import ProgressBar from "../components/common/ProgressBar";
import ExamHeader from "../components/exam/ExamHeader";
import QuestionCard from "../components/exam/QuestionCard";
import QuestionNavigator from "../components/exam/QuestionNavigator";
import SubmitPanel from "../components/exam/SubmitPanel";
import useApiData from "../hooks/useApiData";
import useCountdown from "../hooks/useCountdown";
import useExamAnswers from "../hooks/useExamAnswers";
import useStudent from "../hooks/useStudent";
import { getErrorMessage, submitPracticeSession } from "../services/api";
import { loadExam } from "../services/exam";

/* Loads the session, then checks it can be taken before showing the exam. */
export default function ExamPage() {
  const { sessionId } = useParams();
  const { student } = useStudent();
  const { data, loading, error, reload } = useApiData(() => loadExam(sessionId), [sessionId]);

  if (loading) return <LoadingSpinner message="Getting your paper ready..." />;
  if (error) return <ErrorMessage message={error} onRetry={reload} />;

  const { session, savedAnswers } = data;

  if (session.student_id !== student.id) {
    return (
      <ExamNotice title="This paper belongs to someone else">
        Go back to your own dashboard to choose a paper.
      </ExamNotice>
    );
  }

  if (session.status !== "in_progress") {
    return (
      <ExamNotice title="You've already finished this paper" resultsFor={session.id}>
        Your answers have been submitted and marked.
      </ExamNotice>
    );
  }

  return <ExamScreen session={session} savedAnswers={savedAnswers} />;
}

function ExamNotice({ title, children, resultsFor }) {
  return (
    <section className="card stack pop-in" style={{ alignItems: "center", textAlign: "center" }}>
      <Mascot size={120} />
      <h1>{title}</h1>
      <p>{children}</p>
      <div className="row" style={{ justifyContent: "center" }}>
        {resultsFor && (
          <Link to={`/results/${resultsFor}`} className="button button--primary">
            See my results
          </Link>
        )}
        <Link to="/dashboard" className="button button--secondary">
          Back to my dashboard
        </Link>
      </div>
    </section>
  );
}

function ExamScreen({ session, savedAnswers }) {
  const navigate = useNavigate();
  const questions = session.questions;
  const { answers, statuses, saveError, setAnswer, saveNow, saveAll } = useExamAnswers(session.id, savedAnswers);
  const secondsLeft = useCountdown(session.ends_at);

  const isAnswered = (questionId) => (answers[questionId] ?? "").trim() !== "";
  const unanswered = questions
    .map((question, index) => ({ question, index }))
    .filter(({ question }) => !isAnswered(question.id));

  // Carry on from the first blank question.
  const [index, setIndex] = useState(() => (unanswered.length > 0 ? unanswered[0].index : 0));
  const [showSubmit, setShowSubmit] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [exiting, setExiting] = useState(false);

  const question = questions[index];
  const isLast = index === questions.length - 1;
  const timeIsUp = secondsLeft === 0;

  function goTo(newIndex) {
    saveNow(question.id);
    setShowSubmit(false);
    setIndex(newIndex);
  }

  function openSubmit() {
    saveNow(question.id);
    setSubmitError("");
    setShowSubmit(true);
  }

  async function submit(becauseTimeIsUp = false) {
    setSubmitting(true);
    setSubmitError("");

    const allSaved = await saveAll();
    // When time is up the server stops accepting answers, so submit anyway.
    if (!allSaved && !becauseTimeIsUp) {
      setSubmitError("Some answers aren't saved yet. Check your internet connection and try again.");
      setSubmitting(false);
      return;
    }

    try {
      // The student has already seen which questions are blank.
      await submitPracticeSession(session.id, true);
      navigate(`/results/${session.id}`, { replace: true });
    } catch (error) {
      setSubmitError(getErrorMessage(error));
      setSubmitting(false);
    }
  }

  async function handleExit() {
    setExiting(true);
    if (await saveAll()) {
      navigate("/dashboard");
    } else {
      setExiting(false); // the "not saved" message explains why
    }
  }

  // Submit automatically, once, when a timed paper runs out of time.
  const timeUpHandled = useRef(false);
  useEffect(() => {
    if (timeIsUp && !timeUpHandled.current) {
      timeUpHandled.current = true;
      submit(true);
    }
  });

  return (
    <div className="stack">
      <ExamHeader title={session.paper_title} secondsLeft={secondsLeft} onExit={handleExit} exiting={exiting} />

      <div className="stack" style={{ gap: "var(--space-2)" }}>
        <span className="list-card__meta">
          {questions.length - unanswered.length} of {questions.length} answered
        </span>
        <ProgressBar
          value={questions.length - unanswered.length}
          max={questions.length}
          label="Questions answered"
          colour="mint"
        />
      </div>

      <QuestionNavigator questions={questions} currentIndex={index} isAnswered={isAnswered} onSelect={goTo} />

      {saveError && !timeIsUp && <ErrorMessage message={`Your answer isn't saved yet. ${saveError}`} onRetry={saveAll} />}

      {timeIsUp ? (
        <section className="card stack pop-in" style={{ alignItems: "center", textAlign: "center" }}>
          <Mascot size={110} />
          <h2>Time's up!</h2>
          <p>Well done for working so hard. We're sending your answers to be marked.</p>
          {submitError && <ErrorMessage message={submitError} />}
          {submitError && (
            <button type="button" className="button button--primary" onClick={() => submit(true)} disabled={submitting}>
              <RefreshCw size={20} aria-hidden="true" />
              Try sending again
            </button>
          )}
        </section>
      ) : showSubmit ? (
        <SubmitPanel
          questionCount={questions.length}
          unanswered={unanswered}
          submitting={submitting}
          error={submitError}
          onSubmit={() => submit()}
          onGoTo={goTo}
          onBack={() => setShowSubmit(false)}
        />
      ) : (
        <>
          <QuestionCard
            key={question.id}
            question={question}
            answer={answers[question.id] ?? ""}
            status={statuses[question.id]}
            onChange={(text) => setAnswer(question.id, text)}
            onEnter={() => (isLast ? openSubmit() : goTo(index + 1))}
          />

          <div className="exam-actions">
            <button type="button" className="button button--secondary" onClick={() => goTo(index - 1)} disabled={index === 0}>
              <ArrowLeft size={22} aria-hidden="true" />
              Previous
            </button>
            {isLast ? (
              <button type="button" className="button button--sunny" onClick={openSubmit}>
                <Flag size={22} aria-hidden="true" />
                Finish
              </button>
            ) : (
              <button type="button" className="button button--primary" onClick={() => goTo(index + 1)}>
                Next
                <ArrowRight size={22} aria-hidden="true" />
              </button>
            )}
          </div>

          {!isLast && (
            <button type="button" className="button button--ghost" style={{ alignSelf: "center" }} onClick={openSubmit}>
              <Flag size={20} aria-hidden="true" />
              I've finished
            </button>
          )}
        </>
      )}
    </div>
  );
}
