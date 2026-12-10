import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { UserPlus } from "lucide-react";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Mascot from "../components/common/Mascot";
import AddProfileForm from "../components/profile/AddProfileForm";
import ProfileCard from "../components/profile/ProfileCard";
import useApiData from "../hooks/useApiData";
import useStudent from "../hooks/useStudent";
import { listStudents } from "../services/api";

/* Welcome and profile selection: "Who's practising today?" */
export default function WelcomePage() {
  const navigate = useNavigate();
  const { selectStudent } = useStudent();
  const { data: students, loading, error, reload } = useApiData(() => listStudents(), []);
  const [adding, setAdding] = useState(false);

  function start(student) {
    selectStudent(student);
    navigate("/dashboard");
  }

  const hasProfiles = students && students.length > 0;

  return (
    <div className="stack">
      <section className="hero pop-in">
        <div>
          <h1>Welcome to Smart SATs Practice!</h1>
          <p>Practise real KS2 maths papers, see how you did, and get friendly help from your AI tutor.</p>
        </div>
        <Mascot size={160} floating />
      </section>

      <section className="stack">
        <h2>Who's practising today?</h2>

        {loading && <LoadingSpinner message="Finding profiles..." />}
        {error && <ErrorMessage message={error} onRetry={reload} />}

        {hasProfiles && (
          <div className="profile-grid">
            {students.map((student) => (
              <ProfileCard key={student.id} student={student} onSelect={start} />
            ))}
            {!adding && (
              <button type="button" className="profile-card profile-card--add" onClick={() => setAdding(true)}>
                <span className="avatar avatar--add" aria-hidden="true">
                  <UserPlus size={32} />
                </span>
                <span className="profile-card__name">Add a profile</span>
              </button>
            )}
          </div>
        )}

        {/* No profiles yet: show the form straight away. */}
        {students && (adding || !hasProfiles) && (
          <AddProfileForm onCreated={start} onCancel={hasProfiles ? () => setAdding(false) : null} />
        )}
      </section>
    </div>
  );
}
