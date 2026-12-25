/** Line icons of the New design. They are decoration, so give the button or row its own words. */
const SHAPES = {
  home: <path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z" />,
  person: (
    <>
      <circle cx="12" cy="8" r="4" />
      <path d="M4.5 20c1-4 4-5.5 7.5-5.5s6.5 1.5 7.5 5.5" />
    </>
  ),
  ac: (
    <>
      <rect x="3" y="5" width="18" height="8" rx="2" />
      <path d="M6 10h9M7 16c0 2-1.5 2-1.5 4M12 16v4M17 16c0 2 1.5 2 1.5 4" />
    </>
  ),
  drop: (
    <>
      <path d="M12 3c3.5 4.5 6 7.5 6 11a6 6 0 0 1-12 0c0-3.5 2.5-6.5 6-11z" />
      <path d="M9 14.5a3 3 0 0 0 3 3" />
    </>
  ),
  bolt: <path d="M13 3 5 14h6l-1 7 8-11h-6z" />,
  flame: <path d="M12 3c1 3.5 5 5.5 5 10.5a5 5 0 0 1-10 0c0-2 1-3.5 2-4.5.5 1.5 1.5 2 2 2 .5-3-.5-5 1-8z" />,
  remote: (
    <>
      <rect x="7" y="3" width="10" height="18" rx="3" />
      <path d="M10.5 7h3M10.5 12h.01M13.5 12h.01M10.5 16h.01M13.5 16h.01" />
    </>
  ),
  box: <path d="M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8" />,
  calendar: (
    <>
      <rect x="4" y="5" width="16" height="15" rx="2" />
      <path d="M4 10h16M8 3v4M16 3v4" />
    </>
  ),
  send: <path d="M4 12 20 4l-5 16-3.5-6.5z" />,
  forward: <path d="M9 5l7 7-7 7" />,
  back: <path d="M15 5l-7 7 7 7" />,
  pin: (
    <>
      <path d="M12 21c4-4.5 6.5-7.5 6.5-11a6.5 6.5 0 0 0-13 0c0 3.5 2.5 6.5 6.5 11z" />
      <circle cx="12" cy="10" r="2.3" />
    </>
  ),
  minus: <path d="M5 12h14" />,
  plus: <path d="M12 5v14M5 12h14" />,
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  clock: (
    <>
      <circle cx="12" cy="12" r="8" />
      <path d="M12 7.5V12l3 2" />
    </>
  ),
  pencil: <path d="M5 19l1-4L16 5l3 3L9 18z" />,
  close: <path d="M6 6l12 12M18 6 6 18" />,
  chat: <path d="M4 5h16v11H10l-5 4v-4H4z" />,
  list: <path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01" />,
  tag: <path d="M4 4h8l8 8-8 8-8-8zM8.5 8.5h.01" />,
  leave: <path d="M10 5H5v14h5M14 8l4 4-4 4M18 12H9" />,
  search: (
    <>
      <circle cx="11" cy="11" r="6" />
      <path d="M20 20l-4.5-4.5" />
    </>
  ),
  warning: <path d="M12 4 3 20h18zM12 10v4M12 17h.01" />,
  spark: <path d="M11 4l1.8 5.2L18 11l-5.2 1.8L11 18l-1.8-5.2L4 11l5.2-1.8zM18.5 15.5v5M16 18h5" />,
  phone: <path d="M6 4h3l1.5 4-2 1.5a11 11 0 0 0 5 5l1.5-2 4 1.5v3a2 2 0 0 1-2 2A15 15 0 0 1 4 6a2 2 0 0 1 2-2z" />,
};

export default function Icon({ name, size = 22 }) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className="flex-none"
    >
      {SHAPES[name]}
    </svg>
  );
}
