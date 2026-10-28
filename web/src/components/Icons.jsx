// A small, consistent set of line icons: 24-unit grid, 1.5px stroke at any size
// (vector-effect keeps the stroke width constant when the icon is scaled to 16/20px).

const PATHS = {
  check: <path d="M5 12.5l4.5 4.5L19 7.5" />,
  x: <path d="M6 6l12 12M18 6L6 18" />,
  alert: (
    <>
      <path d="M12 3.8L2.8 19.8h18.4L12 3.8z" />
      <path d="M12 10v4.2" />
      <path d="M12 17.2v.05" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 11v5.2" />
      <path d="M12 7.8v.05" />
    </>
  ),
  help: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M9.6 9.6a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .9-1 1.5v.5" />
      <path d="M12 16.8v.05" />
    </>
  ),
  ban: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M6 6l12 12" />
    </>
  ),
  search: (
    <>
      <circle cx="11" cy="11" r="6.5" />
      <path d="M16 16l4.5 4.5" />
    </>
  ),
  book: (
    <>
      <path d="M12 6.5C10.5 5 8 4.5 4 4.5v14c4 0 6.5.5 8 2 1.5-1.5 4-2 8-2v-14c-4 0-6.5.5-8 2z" />
      <path d="M12 6.5v14" />
    </>
  ),
  upload: (
    <>
      <path d="M12 15.5V4" />
      <path d="M7.5 8.5L12 4l4.5 4.5" />
      <path d="M4 15.5v3.5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3.5" />
    </>
  ),
  download: (
    <>
      <path d="M12 4v11.5" />
      <path d="M7.5 11L12 15.5 16.5 11" />
      <path d="M4 15.5v3.5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3.5" />
    </>
  ),
  camera: (
    <>
      <path d="M4 8h3l1.5-2h7L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z" />
      <circle cx="12" cy="13" r="3.5" />
    </>
  ),
  arrowRight: (
    <>
      <path d="M5 12h14" />
      <path d="M13 6l6 6-6 6" />
    </>
  ),
  arrowLeft: (
    <>
      <path d="M19 12H5" />
      <path d="M11 6l-6 6 6 6" />
    </>
  ),
  arrowUp: (
    <>
      <path d="M12 19V5" />
      <path d="M6.5 10.5L12 5l5.5 5.5" />
    </>
  ),
  arrowDown: (
    <>
      <path d="M12 5v14" />
      <path d="M6.5 13.5L12 19l5.5-5.5" />
    </>
  ),
  chevronDown: <path d="M6 9l6 6 6-6" />,
  chevronRight: <path d="M9 6l6 6-6 6" />,
  logout: (
    <>
      <path d="M9.5 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h3.5" />
      <path d="M15.5 16l4-4-4-4" />
      <path d="M19.5 12H9.5" />
    </>
  ),
  user: (
    <>
      <circle cx="12" cy="8" r="3.8" />
      <path d="M4.5 20c1.4-3.8 4.3-5.8 7.5-5.8s6.1 2 7.5 5.8" />
    </>
  ),
  lock: (
    <>
      <rect x="5" y="10.5" width="14" height="10" rx="2" />
      <path d="M8 10.5V7.5a4 4 0 0 1 8 0v3" />
    </>
  ),
  eye: (
    <>
      <path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  eyeOff: (
    <>
      <path d="M3.5 3.5l17 17" />
      <path d="M10.4 6.1c.5-.1 1-.1 1.6-.1 6 0 9.5 6 9.5 6a16.5 16.5 0 0 1-3 3.6" />
      <path d="M6.6 6.7C4 8.4 2.5 12 2.5 12S6 18.5 12 18.5c1.6 0 3-.4 4.3-1" />
      <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" />
    </>
  ),
  refresh: (
    <>
      <path d="M19.5 11A7.5 7.5 0 0 0 5.6 7.4L4.5 9" />
      <path d="M4.5 4.5V9H9" />
      <path d="M4.5 13a7.5 7.5 0 0 0 13.9 3.6l1.1-1.6" />
      <path d="M19.5 19.5V15H15" />
    </>
  ),
  plus: <path d="M12 5v14M5 12h14" />,
  send: (
    <>
      <path d="M20.5 3.5L10 14" />
      <path d="M20.5 3.5l-6.5 17-4-6.5-6.5-4 17-6.5z" />
    </>
  ),
  file: (
    <>
      <path d="M14 3.5H7a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-10l-5-5z" />
      <path d="M14 3.5v5h5" />
    </>
  ),
  clock: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7.5V12l3 2" />
    </>
  ),
  shield: <path d="M12 3.5l7 2.8v5.4c0 4.3-3 7.7-7 9.1-4-1.4-7-4.8-7-9.1V6.3l7-2.8z" />,
  similar: (
    <>
      <path d="M5 9.5c2.2-2 4.3-2 7 0s4.8 2 7 0" />
      <path d="M5 15c2.2-2 4.3-2 7 0s4.8 2 7 0" />
    </>
  ),
  activity: <path d="M3 12h4l2.5-6.5 4 13 2.5-6.5H21" />,
  chart: (
    <>
      <path d="M4 4v16h16" />
      <path d="M8.5 16v-4.5" />
      <path d="M12.5 16V8" />
      <path d="M16.5 16v-6" />
    </>
  ),
  message: <path d="M5 5h14a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1h-8l-5 3.5V17H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1z" />,
  external: (
    <>
      <path d="M14 4h6v6" />
      <path d="M20 4l-9 9" />
      <path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
    </>
  ),
  layers: (
    <>
      <path d="M12 4l8.5 4.5L12 13 3.5 8.5 12 4z" />
      <path d="M3.5 12.5L12 17l8.5-4.5" />
      <path d="M3.5 16.5L12 21l8.5-4.5" />
    </>
  ),
  target: (
    <>
      <circle cx="12" cy="12" r="8.5" />
      <circle cx="12" cy="12" r="4.5" />
      <path d="M12 12v.05" />
    </>
  ),
  washer: (
    <>
      <rect x="4.5" y="3" width="15" height="18" rx="2" />
      <path d="M4.5 7h15" />
      <path d="M7.5 5h.01" />
      <path d="M10 5h.01" />
      <circle cx="12" cy="14" r="4.2" />
      <path d="M9.7 14.6c.8-.6 1.5-.6 2.3 0s1.5.6 2.3 0" />
    </>
  ),
  fridge: (
    <>
      <rect x="6" y="2.5" width="12" height="19" rx="2" />
      <path d="M6 9.5h12" />
      <path d="M9 5.2v2" />
      <path d="M9 12.5v3" />
    </>
  ),
  ac: (
    <>
      <rect x="2.5" y="5" width="19" height="8" rx="2" />
      <path d="M5.5 10.5h13" />
      <path d="M8 16c0 1.4-.9 2.1-.9 3.5" />
      <path d="M12 16v3.5" />
      <path d="M16 16c0 1.4.9 2.1.9 3.5" />
    </>
  ),
  microwave: (
    <>
      <rect x="2.5" y="5" width="19" height="14" rx="2" />
      <rect x="5" y="7.5" width="10" height="9" rx="1" />
      <path d="M17.6 9h1" />
      <path d="M17.6 12h1" />
      <path d="M17.6 15h1" />
    </>
  ),
  dishwasher: (
    <>
      <rect x="4.5" y="3" width="15" height="18" rx="2" />
      <path d="M4.5 7.5h15" />
      <path d="M10 5.2h4" />
      <path d="M7.5 17.5h9" />
      <path d="M9 17.5v-4.5" />
      <path d="M12 17.5v-4.5" />
      <path d="M15 17.5v-4.5" />
    </>
  ),
  mic: (
    <>
      <rect x="9" y="3.5" width="6" height="11" rx="3" />
      <path d="M5.5 11.5a6.5 6.5 0 0 0 13 0" />
      <path d="M12 18v2.5" />
    </>
  ),
  stop: <rect x="6.5" y="6.5" width="11" height="11" rx="2" />,
  gauge: (
    <>
      <path d="M4 16a8 8 0 1 1 16 0" />
      <path d="M12 16l4-5" />
    </>
  ),
};

export default function Icon({ name, size = 16, title, className = '' }) {
  const content = PATHS[name];
  if (!content) return null;
  return (
    <svg
      className={`icon ${className}`}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden={title ? undefined : true}
      role={title ? 'img' : undefined}
      focusable="false"
    >
      {title && <title>{title}</title>}
      {content}
    </svg>
  );
}

export function Logo({ size = 28 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true" focusable="false" className="logo">
      {/* Appliance-neutral mark: a diagnostic lens with a signal trace through it. */}
      <rect x="0.5" y="0.5" width="31" height="31" rx="7" fill="var(--btn-primary)" />
      <circle cx="14.5" cy="14.5" r="8" fill="none" stroke="#fff" strokeWidth="1.7" />
      <path d="M20.3 20.3 25 25" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
      <path d="M8.6 15h2.6l1.5-3.6 2.4 7 1.7-4.6h2.4" fill="none" stroke="#fff" strokeWidth="1.5"
            strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
