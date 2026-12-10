import ProgressBar from "../common/ProgressBar";

/* How many of the questions that count (not rejected) are verified, and their answer keys. */
export default function ReviewProgress({ counts }) {
  const items = [
    { label: "Questions verified", value: counts.questionsVerified },
    { label: "Answer keys entered", value: counts.answerKeysEntered },
    { label: "Answer keys verified", value: counts.answerKeysVerified },
  ];

  return (
    <div className="admin-progress">
      {items.map(({ label, value }) => (
        <div key={label} className="admin-progress__item">
          <div className="admin-progress__label">
            <span>{label}</span>
            <strong>
              {value} / {counts.required}
            </strong>
          </div>
          <ProgressBar value={value} max={counts.required} label={label} colour="mint" />
        </div>
      ))}
      <p className="admin-muted admin-progress__note">
        {counts.total} extracted · {counts.rejected} rejected · {counts.blocked} blocked
      </p>
    </div>
  );
}
