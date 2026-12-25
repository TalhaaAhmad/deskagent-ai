import Icon from "@/components/ui/Icon";

const MAX_LENGTH = 1000;

/** The message box. onSend gets the text without spaces around it. */
export default function Composer({ text, placeholder, busy, autoFocus, onChange, onSend }) {
  const words = text.trim();
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (words && !busy) onSend(words);
      }}
      className="flex gap-2.5"
    >
      <input
        aria-label="Message"
        placeholder={placeholder}
        autoComplete="off"
        autoFocus={autoFocus}
        maxLength={MAX_LENGTH}
        value={text}
        onChange={(event) => onChange(event.target.value)}
        className="h-[50px] min-w-0 flex-1 rounded-full border-[1.5px] border-field bg-page px-[18px]"
      />
      <button
        type="submit"
        aria-label="Message bhejein"
        disabled={busy || !words}
        className="grid size-[50px] place-items-center rounded-full bg-brand text-white disabled:opacity-60"
      >
        <Icon name="send" />
      </button>
    </form>
  );
}
