import { avatarColour, initials } from "../../utils/format";

/* A round, coloured badge with the student's initials. */
export default function Avatar({ name, size = 64 }) {
  return (
    <span
      className="avatar"
      style={{ width: size, height: size, fontSize: size * 0.4, background: avatarColour(name) }}
      aria-hidden="true"
    >
      {initials(name)}
    </span>
  );
}
