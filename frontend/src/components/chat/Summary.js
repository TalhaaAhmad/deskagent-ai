import Part from "@/components/chat/Part";
import Stepper from "@/components/chat/Stepper";
import Button from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import { amount, day, rupees, time } from "@/lib/format";

/** The draft to check. Every amount comes from the server, also after + and -. */
export default function Summary({ draft, busy, onChangeTime, onQuantity, onConfirm }) {
  const { booking, customer, order_items: items, total } = draft;
  const least = booking || items.length > 1 ? 0 : 1; // something must be left to confirm
  const where = `${customer.address}, ${customer.area}`;
  return (
    <Part label="Check karke confirm karein">
      <div className="flex items-start gap-3.5 border-b border-line pb-[18px]">
        <Drawing skill={booking?.skill} name={booking?.service_name ?? items[0]?.product_name} size={52} />
        <div className="min-w-0 flex-1 leading-[1.4]">
          <strong className="text-lg tracking-[-0.015em]">{booking?.service_name ?? "Ghar par delivery"}</strong>
          {booking && (
            <p className="tabular-nums">
              {day(booking.start_at)}, {time(booking.start_at)}
            </p>
          )}
          <p className="text-[15px] break-words text-grey">{where}</p>
        </div>
        {booking && (
          <Button look="text" disabled={busy} onClick={onChangeTime} className="-mt-2 -mr-2.5">
            Badlein
          </Button>
        )}
      </div>
      <dl className="border-b border-line py-3">
        {booking && <Line name={booking.service_name} value={amount(booking.price)} />}
        {booking && <Line name="Visit fee" value={amount(booking.visit_fee)} />}
        {items.map((item) => (
          <Line key={item.product_id} name={item.product_name} value={amount(item.line_total)}>
            <Stepper
              name={item.product_name}
              value={item.quantity}
              least={least}
              most={50}
              busy={busy}
              onChange={(quantity) => onQuantity(item, quantity)}
            />
          </Line>
        ))}
      </dl>
      <div className="flex items-baseline justify-between gap-3 pt-4 pb-[18px]">
        <span>Total, cash mein</span>
        <strong className="text-[28px] leading-tight tracking-[-0.03em] tabular-nums">{rupees(total)}</strong>
      </div>
      <Button look="fill" disabled={busy || draft.missing.length > 0} onClick={onConfirm} className="min-h-[50px] w-full">
        {booking ? "Booking confirm karein" : "Order confirm karein"}
      </Button>
    </Part>
  );
}

function Line({ name, value, children }) {
  return (
    <div className="flex min-h-9 items-center gap-2">
      <dt className="min-w-0 flex-1 break-words">{name}</dt>
      {children && <dd>{children}</dd>}
      <dd className="min-w-[58px] text-right tabular-nums">{value}</dd>
    </div>
  );
}
