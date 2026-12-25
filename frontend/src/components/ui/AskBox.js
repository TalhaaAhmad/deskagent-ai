import Icon from "@/components/ui/Icon";

const SIZES = {
  normal: ["h-14 rounded-[18px] text-base", "top-1.5 right-1.5"],
  big: ["h-16 rounded-[20px] text-[17px]", "top-2.5 right-2.5"],
};

/** Where somebody writes to the AI or to the team. onSend gets the words. label is read aloud. */
export default function AskBox({ label, sendLabel, placeholder, value, onChange, onSend, busy, size = "normal", maxLength = 1000, autoFocus }) {
  const [box, button] = SIZES[size];
  const words = value.trim();
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (words && !busy) onSend(words);
      }}
      className="relative w-full"
    >
      <input
        aria-label={label}
        placeholder={placeholder}
        autoComplete="off"
        enterKeyHint="send"
        autoFocus={autoFocus}
        maxLength={maxLength}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={`block w-full bg-white pr-16 pl-5 shadow-ask ${box}`}
      />
      <button
        type="submit"
        aria-label={sendLabel}
        disabled={busy}
        className={`absolute grid size-11 place-items-center rounded-[13px] disabled:cursor-default ${button} ${
          words && !busy ? "bg-ink text-white" : "bg-here text-grey"
        }`}
      >
        <Icon name="send" />
      </button>
    </form>
  );
}
