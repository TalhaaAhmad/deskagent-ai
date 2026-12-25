/** Line drawings of what we repair and sell. They are decoration, so give the row or button its own words. */
const DRAWINGS = {
  ac: (
    <>
      <path fill="white" d="M9 17h46a4 4 0 0 1 4 4v14a5 5 0 0 1-5 5H10a5 5 0 0 1-5-5V21a4 4 0 0 1 4-4z" />
      <path fill="var(--color-bubble)" d="M5.5 32h53v3a5 5 0 0 1-5 5H10.5a5 5 0 0 1-5-5z" />
      <path d="M12 36h40" />
      <path d="M48 24.5h5" />
      <path d="M18 46c0 3-3 3.5-3 7M32 46v8M46 46c0 3 3 3.5 3 7" strokeWidth="1.3" opacity=".55" />
    </>
  ),
  cool: (
    <>
      <path fill="white" d="M9 11h46a4 4 0 0 1 4 4v14a5 5 0 0 1-5 5H10a5 5 0 0 1-5-5V15a4 4 0 0 1 4-4z" />
      <path fill="var(--color-bubble)" d="M5.5 26h53v3a5 5 0 0 1-5 5H10.5a5 5 0 0 1-5-5z" />
      <path d="M12 30h40" />
      <path fill="white" d="M29 43a3 3 0 0 1 6 0v7.5a5 5 0 1 1-6 0z" />
      <path d="M32 46v8M39 44h3M39 48h3" strokeWidth="1.3" />
    </>
  ),
  gas: (
    <>
      <circle fill="white" cx="32" cy="25" r="18" />
      <circle fill="var(--color-bubble)" cx="32" cy="25" r="13.5" />
      <path d="M32 25l7-7M32 14v2.5M21 25h2.5M43 25h-2.5M24.5 17.5l1.5 1.5" />
      <circle cx="32" cy="25" r="1.5" />
      <path d="M28 43v5h8v-5M32 48v3c0 5 12 1 12 8" />
    </>
  ),
  tap: (
    <>
      <path fill="white" d="M20 55V25a13 13 0 0 1 26 0v5h-8v-5a5 5 0 0 0-10 0v30z" />
      <path fill="var(--color-bubble)" d="M15 55h18v4H15z" />
      <path fill="white" d="M37 30h10v4H37z" />
      <path d="M20 38h-7M11 34v8" />
      <path d="M42 41c2.5 3.2 3.5 4.8 3.5 6.5a3.5 3.5 0 0 1-7 0c0-1.7 1-3.3 3.5-6.5z" />
    </>
  ),
  wire: (
    <>
      <rect fill="white" x="8" y="13" width="48" height="38" rx="5" />
      <rect fill="var(--color-bubble)" x="14" y="20" width="10" height="24" rx="2" />
      <rect fill="white" x="27" y="20" width="10" height="24" rx="2" />
      <path d="M14.5 32h9M27.5 32h9" />
      <path d="M46 25v5M43 36v4M49 36v4" strokeWidth="2.2" />
    </>
  ),
  geyser: (
    <>
      <rect fill="white" x="18" y="5" width="28" height="43" rx="9" />
      <path fill="var(--color-bubble)" d="M18.5 36h27v3a9 9 0 0 1-9 9h-9a9 9 0 0 1-9-9z" />
      <circle cx="32" cy="42" r="2.5" />
      <path d="M26 48v11M38 48v11M23.5 53h5M35.5 53h5M27 14h10" />
    </>
  ),
  remote: (
    <>
      <rect fill="white" x="21" y="5" width="22" height="54" rx="6" />
      <rect fill="var(--color-bubble)" x="25.5" y="10" width="13" height="13" rx="2" />
      <path d="M29 16.5h6" />
      <circle fill="var(--color-bubble)" cx="32" cy="31" r="3.5" />
      <path d="M27 39.5h2M35 39.5h2M27 45.5h2M35 45.5h2M27 51.5h2M35 51.5h2" strokeWidth="2.2" />
    </>
  ),
  filter: (
    <>
      <rect fill="white" x="7" y="15" width="50" height="34" rx="4" />
      <rect fill="var(--color-bubble)" x="12" y="20" width="40" height="24" rx="1.5" />
      <path d="M20 20v24M28 20v24M36 20v24M44 20v24M12 28h40M12 36h40" strokeWidth="1" />
      <path d="M28 49v4h8v-4" />
    </>
  ),
  cap: (
    <>
      <path fill="white" d="M19 17v35c0 3 5.8 5 13 5s13-2 13-5V17z" />
      <ellipse fill="var(--color-bubble)" cx="32" cy="17" rx="13" ry="5" />
      <path d="M27 16V8M37 16V8M25 8h4M35 8h4" />
      <path d="M19 29c0 3 5.8 5 13 5s13-2 13-5M19 43c0 3 5.8 5 13 5s13-2 13-5" strokeWidth="1.2" />
    </>
  ),
  box: (
    <>
      <path fill="white" d="M10 21 32 11l22 10v24L32 55 10 45z" />
      <path fill="var(--color-bubble)" d="M32 31v24l22-10V21z" />
      <path d="M10 21l22 10 22-10M32 31v24M21 16l22 10v7" />
    </>
  ),
  home: (
    <>
      <path fill="white" d="M9 31 32 11l23 20v23H9z" />
      <path fill="var(--color-bubble)" d="M26 37h12v17H26z" />
      <path d="M5 34 32 11l27 23M35 46h.01" />
    </>
  ),
};

const BY_SKILL = { ac: "ac", plumbing: "tap", electrical: "wire", geyser: "geyser" };

/** Which drawing fits. skill is a service's skill. A product has none, and its name decides. */
export function drawingOf({ skill, name = "" }) {
  if (skill === "ac") return /gas/i.test(name) ? "gas" : /cool|thand/i.test(name) ? "cool" : "ac";
  if (skill) return BY_SKILL[skill] ?? "home";
  const found = [["remote", /remote/i], ["filter", /filter/i], ["cap", /capacitor|kapas/i]].find(([, words]) => words.test(name));
  return found?.[0] ?? "box";
}

export default function Drawing({ skill, name, size = 48, className = "" }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      stroke="#2b2b2b"
      strokeWidth={88 / size}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`block flex-none ${className}`}
    >
      {DRAWINGS[drawingOf({ skill, name })]}
    </svg>
  );
}
