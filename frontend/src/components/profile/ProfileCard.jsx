import Avatar from "./Avatar";

/* One student profile on the welcome screen. The whole card is a button. */
export default function ProfileCard({ student, onSelect }) {
  return (
    <button type="button" className="profile-card pop-in" onClick={() => onSelect(student)}>
      <Avatar name={student.name} size={72} />
      <span className="profile-card__name">{student.name}</span>
      <span className="badge">Year {student.year_group}</span>
    </button>
  );
}
