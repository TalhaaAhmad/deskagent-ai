import Icon from "@/components/ui/Icon";

/** onBack is left out on the first screen and while a person has the chat. note replaces the line under the name. */
export default function ChatHeader({ home, withPerson, note, busy, onBack, onPerson }) {
  return (
    <header className="flex items-center gap-2.5 border-b border-line bg-white px-4 py-3">
      {home && (
        <span className="grid size-[42px] place-items-center rounded-[14px] bg-brand text-white">
          <Icon name="home" />
        </span>
      )}
      {onBack && (
        <button
          type="button"
          aria-label="Wapas"
          disabled={busy}
          onClick={onBack}
          className="-ml-2.5 grid size-11 place-items-center rounded-xl disabled:opacity-60"
        >
          <Icon name="back" size={24} />
        </button>
      )}
      <div className="min-w-0 flex-1">
        <p className="truncate text-[17px] font-bold">AC and home services</p>
        <p className="text-sm text-grey">{note ?? (withPerson ? "Hamari team" : "AI assistant")}</p>
      </div>
      <button
        type="button"
        aria-label="Team se baat karein"
        disabled={busy || withPerson}
        onClick={onPerson}
        className="flex min-h-11 items-center gap-[7px] rounded-xl bg-soft px-[13px] font-semibold text-brand disabled:opacity-60"
      >
        <Icon name="person" size={20} />
        Team
      </button>
    </header>
  );
}
