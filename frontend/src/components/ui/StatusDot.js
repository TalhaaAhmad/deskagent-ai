const DOTS = {
  ok: "border-dot-ok bg-dot-ok",
  todo: "border-dot-todo bg-dot-todo",
  done: "border-dot-off bg-dot-off",
  off: "border-dot-off bg-white",
};

/** The words carry the meaning. The dot only helps people scan. */
export default function StatusDot({ dot, children }) {
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap">
      <span aria-hidden="true" className={`size-2.5 rounded-full border-2 ${DOTS[dot]}`} />
      {children}
    </span>
  );
}
