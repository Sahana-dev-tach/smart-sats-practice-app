import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { FileText, LogOut } from "lucide-react";
import { clearAdminToken, getAdminToken } from "../../services/adminToken";
import OfflineBanner from "../common/OfflineBanner";
import AdminLogin from "./AdminLogin";

/*
  The frame around the admin screens. They are separate from the children's
  app (no profile needed) and open only with the admin token, which the
  backend checks on every request.
*/
export default function AdminLayout() {
  const [token, setToken] = useState(getAdminToken);

  function signOut() {
    clearAdminToken();
    setToken("");
  }

  return (
    <div className="admin-layout">
      <OfflineBanner />
      <header className="admin-header">
        <Link to="/admin/papers" className="admin-brand">
          Smart SATs <span className="admin-brand__tag">Admin</span>
        </Link>
        {token && (
          <nav className="admin-nav" aria-label="Admin">
            <NavLink to="/admin/papers" className="admin-nav__link">
              <FileText size={16} aria-hidden="true" />
              Papers
            </NavLink>
          </nav>
        )}
        <div className="admin-header__end">
          <Link to="/" className="admin-header__link">
            Back to the app
          </Link>
          {token && (
            <button type="button" className="button button--ghost" onClick={signOut}>
              <LogOut size={16} aria-hidden="true" />
              Sign out
            </button>
          )}
        </div>
      </header>

      <main className="admin-main">
        {token ? <Outlet /> : <AdminLogin onSignedIn={() => setToken(getAdminToken())} />}
      </main>
    </div>
  );
}
