import Card from "@/components/chat/Card";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import KindBadge from "@/components/ui/KindBadge";
import { amount, day, phone, rupees, time } from "@/lib/format";

/** The draft to check. Every amount comes from the server, also after + and -. */
export default function Summary({ draft, busy, onChangeTime, onQuantity }) {
  const { booking, customer, order_items: items, total } = draft;
  const least = booking || items.length > 1 ? 0 : 1; // something must be left to confirm
  return (
    <Card label="Aap ki request">
      {booking && (
        <div className="flex items-center gap-3.5 border-b border-line pb-3.5">
          <DateBadge at={booking.start_at} />
          <div className="min-w-0 flex-1 leading-snug">
            <strong className="text-[19px]">{booking.service_name}</strong>
            <div>{time(booking.start_at)}</div>
          </div>
          <Button look="soft" className="min-h-11" disabled={busy} onClick={onChangeTime}>
            Badlein
          </Button>
        </div>
      )}
      <div className="border-b border-line">
        <Detail icon="pin" title={customer.address} note={customer.area} />
        <Detail icon="person" title={customer.name} note={phone(customer.phone)} />
      </div>
      {items.map((item) => (
        <div key={item.product_id} className="flex items-center gap-3 border-b border-line py-3.5">
          <KindBadge name={item.product_name} className="size-[46px]" />
          <div className="min-w-0 flex-1 leading-snug">
            <strong>{item.product_name}</strong>
            <div className="text-[15px] text-grey">{rupees(item.unit_price)}</div>
          </div>
          <div className="flex items-center gap-1">
            <Step
              icon="minus"
              label={`Ek ${item.product_name} kam karein`}
              className="bg-page"
              disabled={busy || item.quantity <= least}
              onClick={() => onQuantity(item, item.quantity - 1)}
            />
            <strong className="min-w-[26px] text-center">{item.quantity}</strong>
            <Step
              icon="plus"
              label={`Ek ${item.product_name} barhayein`}
              className="bg-soft text-brand"
              disabled={busy}
              onClick={() => onQuantity(item, item.quantity + 1)}
            />
          </div>
        </div>
      ))}
      <dl className="pt-2.5">
        {booking && <Line name={booking.service_name} value={booking.price} />}
        {booking && <Line name="Visit fee" value={booking.visit_fee} />}
        {items.map((item) => (
          <Line key={item.product_id} name={`${item.product_name} x ${item.quantity}`} value={item.line_total} />
        ))}
        <div className="flex items-baseline justify-between pt-2">
          <dt className="text-lg font-bold">Total</dt>
          <dd className="text-[26px] font-extrabold text-brand">{rupees(total)}</dd>
        </div>
      </dl>
    </Card>
  );
}

function DateBadge({ at }) {
  const [name, number] = day(at).split(" ");
  return (
    <div className="w-[60px] flex-none overflow-hidden rounded-[14px] bg-soft text-center leading-tight text-brand">
      <div className="bg-brand py-[3px] text-[13px] font-semibold text-white">{name}</div>
      <div className="pt-[5px] pb-1.5 text-2xl font-extrabold">{number}</div>
    </div>
  );
}

function Detail({ icon, title, note }) {
  return (
    <div className="flex items-center gap-3 py-2.5">
      <span className="text-brand">
        <Icon name={icon} />
      </span>
      <div className="min-w-0 leading-snug">
        <strong className="break-words">{title}</strong>
        <div className="text-[15px] text-grey">{note}</div>
      </div>
    </div>
  );
}

function Step({ icon, label, className, ...props }) {
  return (
    <button
      type="button"
      aria-label={label}
      className={`grid size-11 place-items-center rounded-xl disabled:opacity-60 ${className}`}
      {...props}
    >
      <Icon name={icon} size={20} />
    </button>
  );
}

function Line({ name, value }) {
  return (
    <div className="flex justify-between gap-3 py-[5px]">
      <dt className="min-w-0 break-words">{name}</dt>
      <dd className="font-semibold">{amount(value)}</dd>
    </div>
  );
}
