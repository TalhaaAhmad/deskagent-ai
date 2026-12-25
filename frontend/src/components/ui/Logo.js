/** The arch of a doorway. Put the business name beside it. */
export default function Logo({ size = 28 }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 28 28" className="block flex-none">
      <rect width="28" height="28" rx="8" fill="var(--color-ink)" />
      <path d="M8 21v-7a6 6 0 0 1 12 0v7" fill="none" stroke="white" strokeWidth="2" strokeLinecap="round" />
      <circle cx="14" cy="19.5" r="1.6" fill="white" />
    </svg>
  );
}
