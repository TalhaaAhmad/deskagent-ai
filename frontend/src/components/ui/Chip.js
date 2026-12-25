const TONES = {
  warn: "bg-warn text-warn-ink",
  good: "bg-good text-good-ink",
  part: "bg-part text-part-ink",
  off: "bg-off text-grey",
};

/** A few words about where something stands. tone is warn, good, part or off. The words carry the meaning. */
export default function Chip({ tone, children }) {
  return (
    <span className={`inline-block rounded-[10px] px-3 py-1 text-[15px] font-semibold ${TONES[tone]}`}>{children}</span>
  );
}
