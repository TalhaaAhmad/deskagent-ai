import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";

/** What the AI did, or is doing now. */
export function Work({ now, children }) {
  if (now) {
    return (
      <p role="status" className="flex animate-wait items-center gap-2.5 text-[15px] text-grey">
        <span aria-hidden="true" className="mx-[5px] size-[7px] flex-none rounded-full bg-ink" />
        {children}
      </p>
    );
  }
  return (
    <p className="flex items-start gap-[9px] text-[15px] text-faint">
      <Icon name="check" size={17} className="mt-[3px]" />
      {children}
    </p>
  );
}

/** A part that is finished, in one line. onEdit opens it again. */
export function Folded({ text, busy, onEdit }) {
  return (
    <div className="flex min-h-12 items-center gap-2.5 rounded-xl border border-line py-0.5 pr-1.5 pl-3.5">
      <Icon name="check" size={18} className="text-good" />
      <span className="min-w-0 flex-1 truncate tabular-nums">{text}</span>
      {onEdit && (
        <Button look="text" disabled={busy} onClick={onEdit}>
          Badlein
        </Button>
      )}
    </div>
  );
}
