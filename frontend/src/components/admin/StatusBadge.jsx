import { Ban, CircleAlert, CircleCheck, CircleDashed, Globe, KeyRound } from "lucide-react";

/*
  One clear label for every review state, always with text as well as
  colour, so it can be read by everyone.
*/
const STATES = {
  pending: { label: "Pending review", className: "", icon: CircleDashed },
  pending_review: { label: "In review", className: "", icon: CircleDashed },
  blocked: { label: "Blocked", className: "badge--sunny", icon: CircleAlert },
  verified: { label: "Verified", className: "badge--mint", icon: CircleCheck },
  published: { label: "Published", className: "badge--sky", icon: Globe },
  rejected: { label: "Rejected", className: "badge--coral", icon: Ban },
  missing: { label: "No answer key", className: "badge--muted", icon: KeyRound },
};

export default function StatusBadge({ state, label }) {
  const { label: defaultLabel, className, icon: Icon } = STATES[state] || STATES.pending;

  return (
    <span className={`badge ${className}`}>
      <Icon size={14} aria-hidden="true" />
      {label || defaultLabel}
    </span>
  );
}
