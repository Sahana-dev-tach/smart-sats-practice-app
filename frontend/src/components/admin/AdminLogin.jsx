import { useState } from "react";
import { KeyRound } from "lucide-react";
import { getAdminErrorMessage, listAllPapers } from "../../services/api";
import { clearAdminToken, setAdminToken } from "../../services/adminToken";

/*
  Enter the admin token (ADMIN_TOKEN on the server). It is checked with the
  backend straight away and kept only until this browser tab is closed.
*/
export default function AdminLogin({ onSignedIn }) {
  const [token, setToken] = useState("");
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    if (!token.trim()) return;
    setChecking(true);
    setError("");
    setAdminToken(token);
    try {
      await listAllPapers();
      onSignedIn();
    } catch (loginError) {
      clearAdminToken();
      setError(getAdminErrorMessage(loginError));
      setChecking(false);
    }
  }

  return (
    <form className="admin-card admin-form admin-login" onSubmit={submit} aria-label="Admin sign in">
      <h1>Admin sign in</h1>
      <p className="admin-muted">
        Paper review is for administrators only. Enter the admin token set on the server.
      </p>
      <label className="admin-field">
        <span>Admin token</span>
        <input type="password" autoComplete="off" value={token} onChange={(e) => setToken(e.target.value)} />
      </label>
      {error && (
        <p className="admin-error-text" role="alert">
          {error}
        </p>
      )}
      <div>
        <button type="submit" className="button button--primary" disabled={!token.trim() || checking}>
          <KeyRound size={16} aria-hidden="true" />
          {checking ? "Checking..." : "Sign in"}
        </button>
      </div>
    </form>
  );
}
