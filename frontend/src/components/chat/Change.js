import Part from "@/components/chat/Part";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { day, time } from "@/lib/format";

const short = (at) => `${day(at).split(" ").slice(0, 2).join(" ")}, ${time(at)}`;

/** A cancellation, or a new time the customer named. Only the button here does it. */
export default function Change({ change, busy, onConfirm, onKeep }) {
  const { type, reference, summary, old_start_at: from, new_start_at: to } = change;
  const what = from ? "Booking" : "Order";
  if (type === "cancel") {
    return (
      <Part label="Cancel karna hai?">
        <strong className="text-lg tracking-[-0.015em]">
          {what} {reference} cancel karein?
        </strong>
        <p className="pt-1.5 pb-5 text-grey">{[summary, from && `${day(from)}, ${time(from)}`].filter(Boolean).join(", ")}</p>
        <div className="flex flex-wrap gap-2">
          <Button look="fill" className="flex-1" disabled={busy} onClick={onKeep}>
            {what} rakhein
          </Button>
          <Button className="flex-1 text-danger" disabled={busy} onClick={onConfirm}>
            Cancel karein
          </Button>
        </div>
      </Part>
    );
  }
  return (
    <Part label="Naya waqt">
      <strong>
        {summary}, {reference}
      </strong>
      <dl className="flex flex-wrap items-center gap-x-4 gap-y-2 py-[18px]">
        <Moment name="Abhi" at={from} quiet />
        <Icon name="arrow" className="text-grey" />
        <Moment name="Naya waqt" at={to} />
      </dl>
      <div className="flex flex-wrap gap-2">
        <Button look="fill" className="flex-1" disabled={busy} onClick={onConfirm}>
          Waqt badal dein
        </Button>
        <Button className="flex-1" disabled={busy} onClick={onKeep}>
          Purana rakhein
        </Button>
      </div>
    </Part>
  );
}

function Moment({ name, at, quiet }) {
  return (
    <div className="flex-1 leading-[1.35]">
      <dt className="text-sm text-grey">{name}</dt>
      <dd className={`text-xl font-medium tracking-[-0.025em] whitespace-nowrap tabular-nums sm:text-[22px] ${quiet ? "text-faint" : ""}`}>
        {short(at)}
      </dd>
    </div>
  );
}
