"use client";

import { useState } from "react";
import Part, { PartEnd } from "@/components/chat/Part";
import Button from "@/components/ui/Button";
import Choice from "@/components/ui/Choice";
import Field from "@/components/ui/Field";

/** Name, phone, area and address. fields says which ones are wrong, and problem why, in the customer's language. */
export default function Details({ draft, areas, fields, problem, busy, onSave }) {
  const { customer } = draft;
  const [area, setArea] = useState(customer.area);
  const [note, setNote] = useState(null);

  function submit(event) {
    event.preventDefault();
    if (!area) return setNote("Apna area bhi chunein.");
    const values = Object.fromEntries([...new FormData(event.currentTarget)].map(([name, value]) => [name, value.trim()]));
    setNote(null);
    onSave({ ...values, area });
  }

  const wrong = note ?? problem;
  const input = (name) => ({ name, required: true, maxLength: 200, defaultValue: customer[name] ?? "", "aria-invalid": fields[name] ? true : undefined });
  return (
    <Part label="Pata aur number">
      <form onSubmit={submit} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)] gap-x-3 gap-y-4">
        <Field label="Naam" autoComplete="name" {...input("name")} />
        <Field label="Phone" type="tel" autoComplete="tel" placeholder="0300 0000000" {...input("phone")} />
        <div role="group" aria-label="Area" className="col-span-full">
          <span className="block pb-1.5 text-sm text-grey">Area</span>
          <div className="flex flex-wrap gap-2">
            {areas.map((name) => (
              <Choice key={name} on={name === area} disabled={busy} onClick={() => setArea(name)}>
                {name}
              </Choice>
            ))}
          </div>
        </div>
        <Field
          label="Ghar ka pata"
          autoComplete="street-address"
          placeholder="House, street, phase"
          className="col-span-full"
          {...input("address")}
        />
        <div className="col-span-full -mt-4">
          <PartEnd note={wrong ?? "Number sirf is booking ke liye"} tone={wrong ? "text-danger" : "text-grey"}>
            <Button look="fill" type="submit" disabled={busy}>
              Aage barhein
            </Button>
          </PartEnd>
        </div>
      </form>
    </Part>
  );
}
