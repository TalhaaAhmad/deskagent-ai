/** The picture of a sound. levels go from 0 to 1. */
export default function Bars({ levels, className = "" }) {
  return (
    <span aria-hidden="true" className={`flex h-7 items-center gap-[2px] ${className}`}>
      {levels.map((level, n) => (
        <span key={n} className="min-w-[2px] flex-1 rounded-full bg-current" style={{ height: `${Math.max(12, level * 100)}%` }} />
      ))}
    </span>
  );
}
