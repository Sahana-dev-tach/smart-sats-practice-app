/* A big, colourful number with a label, e.g. "Papers completed: 3". */
export default function StatCard({ icon: Icon, label, value, colour = "purple" }) {
  return (
    <div className={`card card--${colour} stat-card pop-in`}>
      <span className="card__icon">
        <Icon size={28} aria-hidden="true" />
      </span>
      <span className="stat-card__value">{value}</span>
      <span className="stat-card__label">{label}</span>
    </div>
  );
}
