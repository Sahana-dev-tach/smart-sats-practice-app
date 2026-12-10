/* Ollie the owl, the app's friendly mascot. Drawn in SVG, so it is sharp at any size. */
export default function Mascot({ size = 120, floating = false }) {
  return (
    <svg
      className={floating ? "mascot mascot--floating" : "mascot"}
      width={size}
      height={size}
      viewBox="110 120 292 330"
      role="img"
      aria-label="Ollie the owl"
    >
      <ellipse cx="256" cy="300" rx="132" ry="140" fill="#ffd166" />
      <ellipse cx="256" cy="338" rx="84" ry="88" fill="#fff4d6" />
      <path d="M146 196 l18 -62 44 46z" fill="#ffd166" />
      <path d="M366 196 l-18 -62 -44 46z" fill="#ffd166" />
      <circle cx="206" cy="262" r="48" fill="#ffffff" />
      <circle cx="306" cy="262" r="48" fill="#ffffff" />
      <circle cx="214" cy="266" r="22" fill="#2b2459" />
      <circle cx="298" cy="266" r="22" fill="#2b2459" />
      <circle cx="222" cy="258" r="7" fill="#ffffff" />
      <circle cx="306" cy="258" r="7" fill="#ffffff" />
      <path d="M240 306 h32 l-16 22z" fill="#ff8a3d" />
      <path d="M232 360 h20 M242 350 v20" stroke="#6c4cf1" strokeWidth="8" strokeLinecap="round" />
      <path d="M266 352 l14 14 M280 352 l-14 14" stroke="#e5484d" strokeWidth="8" strokeLinecap="round" />
    </svg>
  );
}
