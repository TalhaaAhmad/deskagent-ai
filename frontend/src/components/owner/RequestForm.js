"use client";

import { useEffect, useState } from "react";
import EditForm, { Together } from "@/components/owner/EditForm";
import Field from "@/components/ui/Field";
import KindBadge from "@/components/ui/KindBadge";
import { owner } from "@/lib/api";
import { changes } from "@/lib/forms";

const MOST = 50;

/** Correct a confirmed request. The server checks the time and the stock, and works out the total. */
export default function RequestForm({ request, onSaved, onClose }) {
  const { booking, customer, order_items: items } = request;
  const packed = request.order_status === "packed";
  const [products, setProducts] = useState([]);

  useEffect(() => {
    let current = true;
    // Without the list, everything else can still be edited.
    if (!packed) owner.products().then((found) => current && setProducts(found.items), () => {});
    return () => {
      current = false;
    };
  }, [packed]);

  const others = products.filter(
    (product) => product.active && product.stock > 0 && !items.some((item) => item.product_id === product.id),
  );
  // "2026-12-24T15:00:00+05:00" holds the date and the time that the fields need.
  const saved = {
    start_at: booking?.start_at,
    address: customer.address,
    phone: customer.phone,
    problem: booking?.problem,
    order_items: items.map(({ product_id, quantity }) => ({ product_id, quantity })),
  };

  async function submit(data) {
    const values = { address: data.get("address").trim(), phone: data.get("phone").trim() };
    if (booking) {
      values.start_at = `${data.get("date")}T${data.get("time")}:00+05:00`;
      values.problem = data.get("problem").trim();
    }
    if (!packed) {
      const kept = items.map((item) => ({ product_id: item.product_id, quantity: Number(data.get(`item-${item.product_id}`)) }));
      const added = Number(data.get("add"));
      if (added) kept.push({ product_id: added, quantity: 1 });
      values.order_items = kept.filter((item) => item.quantity > 0);
    }
    const changed = changes(saved, values);
    if (Object.keys(changed).length) await owner.editRequest(request.id, { version: request.version, ...changed });
    onSaved();
  }

  return (
    <EditForm
      back="Requests"
      title={`${customer.name}, no. ${request.reference}`}
      badge={<KindBadge kind={booking?.skill} name={items[0]?.product_name} className="size-[52px]" />}
      onSave={submit}
      onClose={onClose}
    >
      {({ errors }) => (
        <>
          {booking && (
            <div>
              <Together>
                <Field label="Date" name="date" type="date" required defaultValue={booking.start_at.slice(0, 10)} />
                <Field
                  label="Start time"
                  name="time"
                  type="time"
                  step={1800}
                  required
                  defaultValue={booking.start_at.slice(11, 16)}
                  error={errors.start_at}
                />
              </Together>
              {request.technician && (
                <p className="pt-1.5 text-grey">
                  If {request.technician.name} is busy then, you will be asked to assign again.
                </p>
              )}
            </div>
          )}
          <Field label="Address" name="address" required maxLength={200} defaultValue={customer.address} error={errors.address} />
          <Together>
            <Field label="Phone" name="phone" type="tel" required maxLength={30} defaultValue={customer.phone} error={errors.phone} />
            {booking && (
              <Field label="Problem" name="problem" maxLength={200} defaultValue={booking.problem} error={errors.problem} />
            )}
          </Together>
          <div>
            <Together>
              {items.map((item) => (
                <Field
                  key={item.product_id}
                  label={`${item.product_name}, quantity`}
                  name={`item-${item.product_id}`}
                  type="number"
                  inputMode="numeric"
                  min={0}
                  max={MOST}
                  required
                  disabled={packed}
                  defaultValue={item.quantity}
                />
              ))}
              {!packed && (
                <Field as="select" label="Add a product" name="add" defaultValue="" error={errors.order_items}>
                  <option value="">None</option>
                  {others.map((product) => (
                    <option key={product.id} value={product.id}>
                      {product.size ? `${product.name}, ${product.size}` : product.name}
                    </option>
                  ))}
                </Field>
              )}
            </Together>
            <p className="pt-1.5 text-grey">
              {packed
                ? "The order is packed, so its products can't change."
                : `${items.length ? "0 takes a product out. " : ""}The total updates when you save.`}
            </p>
          </div>
        </>
      )}
    </EditForm>
  );
}
