/*
  Seconds left until `endsAt` (an ISO date from the server), updated every
  second. Returns null when there is no end time (an untimed paper).
*/
import { useEffect, useState } from "react";

function secondsUntil(endsAt) {
  if (!endsAt) return null;
  const milliseconds = new Date(endsAt).getTime() - Date.now();
  return Math.max(0, Math.ceil(milliseconds / 1000));
}

export default function useCountdown(endsAt) {
  const [secondsLeft, setSecondsLeft] = useState(() => secondsUntil(endsAt));

  useEffect(() => {
    setSecondsLeft(secondsUntil(endsAt));
    if (!endsAt) return undefined;

    const timer = setInterval(() => setSecondsLeft(secondsUntil(endsAt)), 1000);
    return () => clearInterval(timer);
  }, [endsAt]);

  return secondsLeft;
}

/* 125 -> "2:05" */
export function formatTimeLeft(seconds) {
  const minutes = Math.floor(seconds / 60);
  const rest = String(seconds % 60).padStart(2, "0");
  return `${minutes}:${rest}`;
}
