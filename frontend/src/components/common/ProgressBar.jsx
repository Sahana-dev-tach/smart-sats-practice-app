/* A rounded progress bar. `label` is read out by screen readers. */
export default function ProgressBar({ value, max = 100, label, colour = "purple" }) {
  const percentage = max > 0 ? Math.min(100, Math.max(0, (value / max) * 100)) : 0;

  return (
    <div
      className={colour === "mint" ? "progress progress--mint" : "progress"}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value}
    >
      <div className="progress__fill" style={{ width: `${percentage}%` }} />
    </div>
  );
}
