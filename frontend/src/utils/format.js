/* Small helpers for showing things on screen. No marking or scoring happens here. */

const AVATAR_COLOURS = ["#6c4cf1", "#2f80ed", "#1e9e62", "#e5484d", "#d9822b", "#c2389b"];

/* The same name always gets the same colour. */
export function avatarColour(name = "") {
  let total = 0;
  for (const character of name) {
    total += character.codePointAt(0);
  }
  return AVATAR_COLOURS[total % AVATAR_COLOURS.length];
}

export function initials(name = "") {
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0].toUpperCase())
    .join("");
}

/* "8 December 2026" */
export function formatDate(isoDate) {
  if (!isoDate) return "";
  return new Date(isoDate).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });
}

/* 75 -> "75%", 66.666 -> "67%" (the percentage itself comes from the backend). */
export function formatPercentage(percentage) {
  return `${Math.round(percentage)}%`;
}
