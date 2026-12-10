/*
  Load data from the API, keeping track of loading and errors.

    const { data, loading, error, reload } = useApiData(() => listStudents(), []);

  `error` is already a friendly message. `reload` tries again.
  Admin screens pass getAdminErrorMessage as formatError for exact messages.
*/
import { useCallback, useEffect, useState } from "react";
import { getErrorMessage } from "../services/api";

export default function useApiData(load, dependencies, formatError = getErrorMessage) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  const loadData = useCallback(load, dependencies);

  useEffect(() => {
    let cancelled = false; // ignore replies that arrive after the page has moved on

    setLoading(true);
    setError("");
    loadData()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((loadError) => {
        if (!cancelled) setError(formatError(loadError));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [loadData, attempt]);

  const reload = useCallback(() => setAttempt((count) => count + 1), []);

  return { data, loading, error, reload };
}
