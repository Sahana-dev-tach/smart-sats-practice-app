/*
  The student's answers during an exam, kept in step with the server.

  Answers are never stored on the device. Each answer is sent to the
  backend shortly after the student stops typing, and straight away when
  saveNow / saveAll is called (moving question, leaving, submitting).

    const { answers, statuses, setAnswer, saveNow, saveAll, hasUnsaved } =
      useExamAnswers(sessionId, savedAnswers);

  statuses[questionId] is "saving", "saved", "unsaved" or "error".
*/
import { useCallback, useEffect, useRef, useState } from "react";
import { getErrorMessage, saveAnswer } from "../services/api";

export const SAVE_DELAY_MS = 1000;

export default function useExamAnswers(sessionId, savedAnswers) {
  const [answers, setAnswers] = useState(savedAnswers);
  const [statuses, setStatuses] = useState({});
  const [saveError, setSaveError] = useState("");

  const latest = useRef({ ...savedAnswers }); // what the student has typed
  const onServer = useRef({ ...savedAnswers }); // what the server has
  const timers = useRef({});
  const queues = useRef({}); // one save at a time per question, in order

  const setStatus = (questionId, status) =>
    setStatuses((current) => ({ ...current, [questionId]: status }));

  const sendLatest = useCallback(
    async (questionId) => {
      const text = latest.current[questionId] ?? "";
      if (text === (onServer.current[questionId] ?? "")) {
        setStatus(questionId, "saved");
        return true;
      }

      setStatus(questionId, "saving");
      try {
        await saveAnswer(sessionId, questionId, text);
        onServer.current[questionId] = text;
        // Only "saved" if nothing new was typed while saving.
        const upToDate = (latest.current[questionId] ?? "") === text;
        setStatus(questionId, upToDate ? "saved" : "unsaved");
        setSaveError("");
        return upToDate;
      } catch (error) {
        setStatus(questionId, "error");
        setSaveError(getErrorMessage(error));
        return false;
      }
    },
    [sessionId]
  );

  const saveNow = useCallback(
    (questionId) => {
      clearTimeout(timers.current[questionId]);
      const previous = queues.current[questionId] || Promise.resolve(true);
      const next = previous.then(() => sendLatest(questionId));
      queues.current[questionId] = next;
      return next;
    },
    [sendLatest]
  );

  const setAnswer = useCallback(
    (questionId, text) => {
      latest.current[questionId] = text;
      setAnswers((current) => ({ ...current, [questionId]: text }));
      setStatus(questionId, "unsaved");

      clearTimeout(timers.current[questionId]);
      timers.current[questionId] = setTimeout(() => saveNow(questionId), SAVE_DELAY_MS);
    },
    [saveNow]
  );

  /* Save every changed answer. Resolves to true when all are on the server. */
  const saveAll = useCallback(async () => {
    const changed = Object.keys(latest.current).filter(
      (questionId) => (latest.current[questionId] ?? "") !== (onServer.current[questionId] ?? "")
    );
    const results = await Promise.all(changed.map((questionId) => saveNow(questionId)));
    return results.every(Boolean);
  }, [saveNow]);

  const hasUnsaved = Object.values(statuses).some((status) => status !== "saved");

  // Stop waiting timers when leaving the exam screen.
  useEffect(() => {
    const waiting = timers.current;
    return () => Object.values(waiting).forEach(clearTimeout);
  }, []);

  // Ask the browser to warn before closing the page with unsaved answers.
  useEffect(() => {
    if (!hasUnsaved) return undefined;
    const warn = (event) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [hasUnsaved]);

  return { answers, statuses, saveError, setAnswer, saveNow, saveAll, hasUnsaved };
}
