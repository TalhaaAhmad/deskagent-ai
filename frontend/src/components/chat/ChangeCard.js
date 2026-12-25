import Card from "@/components/chat/Card";
import Icon from "@/components/ui/Icon";
import KindBadge from "@/components/ui/KindBadge";
import { day, time } from "@/lib/format";

/** A new time, or a cancellation, that waits for the customer's button. onAsk gets the words to send. */
export default function ChangeCard({ change, busy, onAsk }) {
  const { type, reference, summary, skill, old_start_at: before, new_start_at: after } = change;
  const what = before ? "Booking" : "Order";
  return (
    <>
      <Card label={type === "cancel" ? `${what} ${reference}` : "Naya waqt"}>
        <div className="flex items-center gap-3">
          <KindBadge kind={skill} name={summary} className="size-[46px]" />
          <div className="min-w-0 leading-snug">
            <strong className="text-lg break-words">{summary}</strong>
            <div className="text-grey">
              {what} {reference}
              {type === "cancel" && before && `, ${day(before)}, ${time(before)}`}
            </div>
          </div>
        </div>
        {type === "cancel" ? (
          <p className="mt-3.5 rounded-[14px] bg-warn px-3.5 py-3 text-warn-deep">
            {before ? "Ye poori booking cancel hogi." : "Ye poora order cancel hoga."}
          </p>
        ) : (
          <div className="flex items-center gap-2 pt-3.5">
            <When label="Purana" at={before} className="bg-page text-grey" />
            <span className="text-grey">
              <Icon name="forward" size={20} />
            </span>
            <When label="Naya" at={after} className="bg-soft text-brand" />
          </div>
        )}
      </Card>
      {type === "cancel" && before && (
        <button
          type="button"
          disabled={busy}
          onClick={() => onAsk("Cancel ke bajaye waqt badal dein")}
          className="flex min-h-[52px] items-center justify-between rounded-[20px] bg-white px-[18px] font-semibold shadow-card disabled:opacity-60"
        >
          Cancel ke bajaye waqt badlein
          <Icon name="forward" size={20} />
        </button>
      )}
    </>
  );
}

function When({ label, at, className }) {
  return (
    <div className={`min-w-0 flex-1 rounded-2xl p-3.5 leading-snug ${className}`}>
      <div className="text-[15px]">{label}</div>
      <strong className="text-lg">{day(at)}</strong>
      <div>{time(at)}</div>
    </div>
  );
}
