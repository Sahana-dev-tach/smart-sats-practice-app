/*
  Load an admin-only image (a PDF page or a question) with the admin token.

    const { url, loading, error } = useAdminFile(`/questions/${id}/image`);

  The local object URL is released when the path changes or the screen closes.
*/
import { useEffect, useState } from "react";
import { fetchAdminFileUrl, getAdminErrorMessage } from "../services/api";

function release(url) {
  if (url && typeof URL.revokeObjectURL === "function") URL.revokeObjectURL(url);
}

export default function useAdminFile(path) {
  const [state, setState] = useState({ url: null, loading: Boolean(path), error: "" });

  useEffect(() => {
    if (!path) {
      setState({ url: null, loading: false, error: "" });
      return undefined;
    }

    let cancelled = false;
    let objectUrl = null;
    setState({ url: null, loading: true, error: "" });

    fetchAdminFileUrl(path)
      .then((url) => {
        objectUrl = url;
        if (cancelled) release(url);
        else setState({ url, loading: false, error: "" });
      })
      .catch((error) => {
        if (!cancelled) setState({ url: null, loading: false, error: getAdminErrorMessage(error) });
      });

    return () => {
      cancelled = true;
      release(objectUrl);
    };
  }, [path]);

  return state;
}
