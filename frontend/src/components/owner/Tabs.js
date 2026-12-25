/** Parts of a page, or filters of a list: [{ key, name, count }]. */
export default function Tabs({ label, tabs, current, onChange }) {
  return (
    <div role="group" aria-label={label} className="no-bar flex gap-6 overflow-x-auto border-b border-line">
      {tabs.map(({ key, name, count }) => (
        <button
          key={key}
          type="button"
          aria-pressed={key === current}
          onClick={() => onChange(key)}
          className={`-mb-px flex min-h-11 flex-none items-center gap-[7px] border-b-2 whitespace-nowrap ${
            key === current ? "border-ink text-ink" : "border-transparent text-grey"
          }`}
        >
          {name}
          {count !== undefined && <span className="text-grey tabular-nums">{count}</span>}
        </button>
      ))}
    </div>
  );
}
