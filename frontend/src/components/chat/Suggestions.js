/** Short answers the AI offers. Tapping one sends its words. */
export default function Suggestions({ words, busy, onPick }) {
  return (
    <div role="group" aria-label="Jawab chunein" className="flex flex-wrap gap-2">
      {words.map((answer) => (
        <button
          key={answer}
          type="button"
          disabled={busy}
          onClick={() => onPick(answer)}
          className="min-h-11 rounded-full bg-soft px-4 text-left font-medium text-brand disabled:opacity-60"
        >
          {answer}
        </button>
      ))}
    </div>
  );
}
