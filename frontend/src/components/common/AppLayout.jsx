import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { BookOpen, House, Sparkles, TrendingUp, Users } from "lucide-react";
import useStudent from "../../hooks/useStudent";
import Avatar from "../profile/Avatar";
import Mascot from "./Mascot";
import OfflineBanner from "./OfflineBanner";

const NAV_LINKS = [
  { to: "/dashboard", label: "Home", icon: House },
  { to: "/papers", label: "Papers", icon: BookOpen },
  { to: "/progress", label: "Progress", icon: TrendingUp },
  { to: "/tutor", label: "AI Tutor", icon: Sparkles },
];

/*
  The frame around most screens: a header, the page, and the navigation
  (a bottom tab bar on phones, a row at the top on bigger screens).
  The welcome screen hides the navigation until a profile is chosen.
*/
export default function AppLayout({ showNav = true }) {
  const { student, clearStudent } = useStudent();
  const navigate = useNavigate();

  function switchProfile() {
    clearStudent();
    navigate("/");
  }

  return (
    <div className="app-layout">
      <OfflineBanner />

      <header className="app-header">
        <Link to={student ? "/dashboard" : "/"} className="app-brand">
          <Mascot size={40} />
          <span className="app-brand__name">Smart SATs</span>
        </Link>

        {showNav && (
          <nav className="app-nav" aria-label="Main">
            {NAV_LINKS.map(({ to, label, icon: Icon }) => (
              <NavLink key={to} to={to} className="app-nav__link">
                <Icon size={22} aria-hidden="true" />
                {label}
              </NavLink>
            ))}
          </nav>
        )}

        {showNav && student && (
          <div className="student-chip">
            <Avatar name={student.name} size={36} />
            <span className="student-chip__name">{student.name}</span>
            <button type="button" className="button button--ghost student-chip__switch" onClick={switchProfile}>
              <Users size={20} aria-hidden="true" />
              Switch
            </button>
          </div>
        )}
      </header>

      <main className="app-main">
        <Outlet />
      </main>
    </div>
  );
}
