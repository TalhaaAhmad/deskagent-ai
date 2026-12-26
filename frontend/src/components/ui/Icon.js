/** Line icons of the Premium design. They are decoration, so give the button or row its own words. */
const SHAPES = {
  home: <path d="M4 11l8-7 8 7v9H4z" />,
  list: <path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01" />,
  chat: <path d="M4 5h16v11H10l-5 4v-4H4z" />,
  assistant: (
    <>
      <path d="M13 5H4v11h1v4l5-4h10v-5" />
      <path d="M18 2.5l1.1 2.9L22 6.5l-2.9 1.1L18 10.5l-1.1-2.9L14 6.5l2.9-1.1z" />
    </>
  ),
  tag: <path d="M4 4h8l8 8-8 8-8-8zM8.5 8.5h.01" />,
  calendar: (
    <>
      <rect x="4" y="5" width="16" height="15" rx="2" />
      <path d="M4 10h16M8 3v4M16 3v4" />
    </>
  ),
  leave: <path d="M10 5H5v14h5M14 8l4 4-4 4M18 12H9" />,
  person: (
    <>
      <circle cx="12" cy="8" r="3.5" />
      <path d="M5 20c.7-4 3.5-5.5 7-5.5s6.3 1.5 7 5.5" />
    </>
  ),
  write: (
    <>
      <path d="M12 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-6" />
      <path d="M10 14l1-4 8-8 3 3-8 8z" transform="translate(-1 1)" />
    </>
  ),
  send: <path d="M12 19V5M6 11l6-6 6 6" />,
  mic: (
    <>
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3" />
    </>
  ),
  play: <path d="M8.5 5.5v13l10-6.5z" fill="currentColor" />,
  pause: <path d="M9 6.5v11M15 6.5v11" strokeWidth="3" />,
  bin: <path d="M5 7h14M9.5 7V4.5h5V7M7 7l.8 12.5h8.4L17 7M10.5 10.5v5.5M13.5 10.5v5.5" />,
  back: <path d="M15 5l-7 7 7 7" />,
  forward: <path d="M9 5l7 7-7 7" />,
  arrow: <path d="M5 12h14M13 6l6 6-6 6" />,
  pin: (
    <>
      <path d="M12 21c4-4.5 6.5-7.5 6.5-11a6.5 6.5 0 0 0-13 0c0 3.5 2.5 6.5 6.5 11z" />
      <circle cx="12" cy="10" r="2.3" />
    </>
  ),
  cash: (
    <>
      <rect x="3" y="6" width="18" height="12" rx="2" />
      <circle cx="12" cy="12" r="2.5" />
    </>
  ),
  minus: <path d="M5 12h14" />,
  plus: <path d="M12 5v14M5 12h14" />,
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  close: <path d="M6 6l12 12M18 6 6 18" />,
  search: (
    <>
      <circle cx="11" cy="11" r="6" />
      <path d="M20 20l-4.5-4.5" />
    </>
  ),
  warning: <path d="M12 4 3 20h18zM12 10v4M12 17h.01" />,
  phone: <path d="M6 4h3l1.5 4-2 1.5a11 11 0 0 0 5 5l1.5-2 4 1.5v3a2 2 0 0 1-2 2A15 15 0 0 1 4 6a2 2 0 0 1 2-2z" />,
  remote: (
    <>
      <rect x="7" y="3" width="10" height="18" rx="3" />
      <path d="M10.5 7h3M10.5 12h.01M13.5 12h.01M10.5 16h.01M13.5 16h.01" />
    </>
  ),
};

export default function Icon({ name, size = 20, className = "" }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`flex-none ${className}`}
    >
      {SHAPES[name]}
    </svg>
  );
}
