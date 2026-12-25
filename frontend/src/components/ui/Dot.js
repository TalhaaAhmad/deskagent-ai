const COLOURS = { warn: "bg-warn", good: "bg-good", idle: "bg-idle" };

/** Where something stands: a coloured dot and words. The words carry the meaning. tone is warn, good or idle. */
export default function Dot({ tone, children }) {
  return (
    <span className={`inline-flex items-center gap-[9px] whitespace-nowrap ${tone === "idle" ? "text-grey" : ""}`}>
      <span className={`size-2 flex-none rounded-full ${COLOURS[tone]}`} />
      {children}
    </span>
  );
}
