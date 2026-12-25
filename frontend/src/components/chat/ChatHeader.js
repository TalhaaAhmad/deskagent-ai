import IconButton from "@/components/ui/IconButton";
import Icon from "@/components/ui/Icon";
import Logo from "@/components/ui/Logo";
import { BUSINESS } from "@/lib/brand";

/** onNew starts a new chat, and is left out while there is nothing to leave. */
export default function ChatHeader({ withPerson, busy, onNew, onPerson }) {
  return (
    <header className="flex items-center gap-2.5 py-2.5 pr-3 pl-5 lg:px-7 lg:py-4">
      <Logo />
      <span className="min-w-0 flex-1 truncate text-[17px] font-medium tracking-[-0.02em]">
        {BUSINESS}
        {withPerson && <span className="text-[15px] font-normal text-grey"> · Hamari team</span>}
      </span>
      {onNew && <IconButton icon="write" size={20} label="Nayi baat shuru karein" disabled={busy} onClick={onNew} />}
      <button
        type="button"
        aria-label="Team se baat karein"
        disabled={busy || withPerson}
        onClick={onPerson}
        className="flex h-11 min-w-11 items-center justify-center gap-2 rounded-full text-grey disabled:opacity-40 lg:px-3"
      >
        <Icon name="person" size={21} />
        <span className="hidden lg:inline">Team se baat karein</span>
      </button>
    </header>
  );
}
