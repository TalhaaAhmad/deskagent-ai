import Part from "@/components/chat/Part";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { day, rupees, time } from "@/lib/format";

const SAYS = {
  confirmed: ["Booking pakki hai", "Order mil gaya"],
  completed: ["Kaam mukammal ho gaya", "Order mukammal ho gaya"],
  cancelled: ["Booking cancel ho gayi", "Order cancel ho gaya"],
};

/** A confirmed request. onAsk gets the words to send to the AI, which can move or cancel it. */
export default function Booking({ request, busy, onAsk }) {
  const { booking, customer, order_items: items, reference, status, technician, total } = request;
  const names = [
    booking?.service_name,
    ...items.map((item) => (item.quantity > 1 ? `${item.product_name} x ${item.quantity}` : item.product_name)),
  ].filter(Boolean);
  const open = status === "confirmed";
  const visit = technician ? `Technician ${technician.name}` : "Technician ka naam yahin aa jayega";
  return (
    <Part label={`${booking ? "Booking" : "Order"} ${reference}`} className="overflow-hidden">
      <div className={`flex items-end justify-between gap-3 p-[18px] ${open ? "bg-ink text-white" : "bg-soft"}`}>
        <div className="min-w-0">
          <p className={`flex items-center gap-2 text-[15px] ${open ? "text-idle" : "text-grey"}`}>
            <Icon name={status === "cancelled" ? "close" : "check"} size={18} />
            {SAYS[status][booking ? 0 : 1]}
          </p>
          <strong className="block pt-4 text-[22px] leading-[1.15] tracking-[-0.03em] tabular-nums min-[360px]:text-[26px]">
            {booking ? `${day(booking.start_at).split(" ").slice(0, 2).join(" ")}, ${time(booking.start_at)}` : rupees(total)}
          </strong>
        </div>
        <div className="text-right">
          <p className={`text-sm ${open ? "text-idle" : "text-grey"}`}>Number</p>
          <strong className="text-[22px] leading-[1.15] tracking-[-0.03em] tabular-nums min-[360px]:text-[26px]">{reference}</strong>
        </div>
      </div>
      <ul className="px-[18px] py-2.5">
        <Fact icon="pin" text={customer.address} note={customer.area} />
        <Fact
          icon={booking ? "person" : "tag"}
          text={names.join(", ")}
          note={open ? (booking ? visit : "Delivery ka din team batayegi") : null}
        />
        <Fact icon="cash" text={rupees(total)} note={open ? "Cash, kaam ya delivery ke baad" : null} />
      </ul>
      {open && (
        <div className="flex gap-2 px-[18px] pb-[18px]">
          {booking && (
            <Button className="flex-1" disabled={busy} onClick={() => onAsk(`Booking ${reference} ka waqt badalna hai`)}>
              Waqt badlein
            </Button>
          )}
          <Button
            className="flex-1"
            disabled={busy}
            onClick={() => onAsk(`${booking ? "Booking" : "Order"} ${reference} cancel karna hai`)}
          >
            Cancel karein
          </Button>
        </div>
      )}
    </Part>
  );
}

function Fact({ icon, text, note }) {
  return (
    <li className="flex gap-3 py-[9px] leading-[1.4]">
      <Icon name={icon} className="mt-0.5 text-grey" />
      <span className="min-w-0 flex-1 break-words">
        {text}
        {note && <span className="block text-[15px] text-grey">{note}</span>}
      </span>
    </li>
  );
}
