import Card from "@/components/chat/Card";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { longDay, rupees, time } from "@/lib/format";

const ENDED = { cancelled: "Ye request cancel ho chuki hai", completed: "Ye kaam mukammal ho chuka hai" };

/** The confirmed request. onAsk gets the words to send to the AI, which can move or cancel it. The form has no AI. */
export default function Confirmed({ request, busy, onAsk }) {
  const { booking, order_items: items, reference, status, total } = request;
  const what = booking ? "booking" : "order";
  const names = [booking?.service_name, ...items.map((item) => item.product_name)].filter(Boolean);
  return (
    <div className="flex flex-col gap-3.5 px-4 pt-[26px] pb-[18px]">
      <div className="flex flex-col items-center gap-3 text-center">
        <span className="grid size-[76px] place-items-center rounded-full bg-good text-good-ink">
          <Icon name="check" size={40} />
        </span>
        <h1 className="text-[26px] leading-tight font-extrabold">
          {ENDED[status] ?? (booking ? "Booking pakki ho gayi" : "Order pakka ho gaya")}
        </h1>
      </div>
      <section className="flex items-center justify-between gap-4 rounded-[20px] bg-brand px-5 py-3.5 text-white">
        <p className="leading-tight">
          Aap ka {what} number
          <span className="block text-[15px] text-side-ink">Screenshot le lein</span>
        </p>
        <strong className="text-[34px] leading-tight font-extrabold">{reference}</strong>
      </section>
      {status === "confirmed" && (
        <>
          <Card label="Ab kya hoga">
            <ol>
              <Next done title={booking ? "Booking mil gayi" : "Order mil gaya"} note={names.join(" aur ")} />
              {booking ? (
                <Next title="Technician aayega" note={`${longDay(booking.start_at)}, ${time(booking.start_at)}`} />
              ) : (
                <Next title="Order deliver hoga" note={request.customer.address} />
              )}
              <Next last title="Cash mein payment" note={`${rupees(total)}, ${booking ? "kaam ke baad" : "delivery par"}`} />
            </ol>
          </Card>
          <div hidden={!onAsk} className={`gap-3 ${onAsk ? "grid" : ""} ${booking ? "grid-cols-2" : ""}`}>
            {booking && (
              <Button disabled={busy} onClick={() => onAsk(`Booking ${reference} ka waqt badalna hai`)}>
                <Icon name="calendar" size={20} />
                Waqt badlein
              </Button>
            )}
            <Button disabled={busy} onClick={() => onAsk(`${booking ? "Booking" : "Order"} ${reference} cancel karna hai`)}>
              <Icon name="close" size={20} />
              Cancel
            </Button>
          </div>
        </>
      )}
    </div>
  );
}

function Next({ title, note, done, last }) {
  return (
    <li className="flex gap-3.5">
      <div className="flex flex-col items-center">
        <span
          className={`grid size-7 place-items-center rounded-full ${done ? "bg-good-ink text-white" : "bg-soft text-brand"}`}
        >
          <Icon name={done ? "check" : "clock"} size={16} />
        </span>
        {!last && <span className="min-h-4 w-0.5 flex-1 bg-line" />}
      </div>
      <div className={`min-w-0 leading-snug ${last ? "" : "pb-3.5"}`}>
        <strong>{title}</strong>
        <div className="text-[15px] break-words text-grey">{note}</div>
      </div>
    </li>
  );
}
