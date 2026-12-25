"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import KindBadge from "@/components/ui/KindBadge";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { amount, phone, rupees, when } from "@/lib/format";

const ENDED = { completed: "Completed. Nothing left to do.", cancelled: "Cancelled. Nothing left to do." };

/** One request, with the one thing to do next. onChange runs after every change, and onEdit gets the request. */
export default function RequestPanel({ id, onChange, onEdit }) {
  const [request, setRequest] = useState(null);
  const [free, setFree] = useState([]);
  const [choice, setChoice] = useState(null); // a technician's id
  const [reassigning, setReassigning] = useState(false);
  const [sure, setSure] = useState(false); // Cancel was pressed once
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    Promise.all([owner.request(id), owner.freeTechnicians(id)])
      .then(([loaded, technicians]) => {
        if (!current) return;
        setRequest(loaded);
        setFree(technicians.items);
        setChoice(loaded.technician?.id ?? technicians.items[0]?.id ?? null);
      })
      .catch((problem) => current && setError(problem.message));
    return () => {
      current = false;
    };
  }, [id, attempt]);

  async function save(call) {
    setSaving(true);
    setError(null);
    try {
      setRequest(await call());
      setReassigning(false);
      onChange();
      window.dispatchEvent(new Event(OWNER_CHANGED));
    } catch (problem) {
      setError(problem.message);
      setAttempt(attempt + 1); // someone else may have changed it, so show what is true now
    }
    setSure(false);
    setSaving(false);
  }

  if (!request) {
    return (
      <Frame>
        {error ? (
          <div role="alert" className="flex flex-wrap items-center gap-3">
            <p className="text-danger">{error}</p>
            <Button
              onClick={() => {
                setError(null);
                setAttempt(attempt + 1);
              }}
            >
              Try again
            </Button>
          </div>
        ) : (
          <p className="text-grey">Loading the request</p>
        )}
      </Frame>
    );
  }

  const { booking, customer, order_items: items, next_step: step, version } = request;
  const choosing = step === "assign" || reassigning;
  const chosen = free.find((person) => person.id === choice);
  const next = choosing
    ? {
        words: chosen ? `Assign ${chosen.name}` : "Nobody is free then",
        blocked: !chosen || chosen.id === request.technician?.id,
        call: () => owner.assign(id, choice, version),
      }
    : {
        pack: { words: "Mark packed", call: () => owner.pack(id, version) },
        finish: { words: "Mark completed", call: () => owner.setStatus(id, "completed", version) },
      }[step];

  return (
    <Frame>
      <div className="flex items-center gap-3 pb-3.5">
        <KindBadge kind={booking?.skill} name={items[0]?.product_name} />
        <div className="min-w-0 leading-snug">
          <h2 className="truncate text-xl font-bold">{customer.name}</h2>
          <p className="text-[15px] text-grey">No. {request.reference}</p>
        </div>
        <Link
          href={`/owner/chats?id=${request.conversation_id}`}
          aria-label={`Chat with ${customer.name}`}
          className="ml-auto grid size-11 flex-none place-items-center rounded-xl bg-soft text-brand"
        >
          <Icon name="chat" />
        </Link>
      </div>

      <ul className="flex flex-col gap-2.5 border-t border-line py-3.5">
        <Detail icon="clock">
          <strong>{booking ? when(booking.start_at) : "Delivery"}</strong>
        </Detail>
        <Detail icon="pin">
          {customer.address}, {customer.area}
        </Detail>
        <Detail icon="phone">
          <a href={`tel:${customer.phone}`} className="text-brand underline-offset-4 hover:underline">
            {phone(customer.phone)}
          </a>
        </Detail>
        {request.technician && (
          <Detail icon="person">
            {request.technician.name} {step === "done" ? "went" : "is going"}
          </Detail>
        )}
      </ul>

      <dl className="border-t border-line py-3">
        {booking && (
          <Line
            name={booking.problem ? `${booking.service_name}, ${booking.problem}` : booking.service_name}
            value={amount(booking.price)}
          />
        )}
        {items.map((item) => (
          <Line key={item.product_id} name={`${item.product_name}, ${item.quantity}`} value={amount(item.line_total)} />
        ))}
        {booking && <Line name="Visit fee" value={amount(booking.visit_fee)} />}
        <div className="flex justify-between pt-2 text-xl font-bold">
          <dt>Total</dt>
          <dd>{rupees(request.total)}</dd>
        </div>
      </dl>

      {choosing && (
        <fieldset className="border-t border-line pt-3.5 pb-1">
          <legend className="sr-only">Technician</legend>
          <strong>Who is going?</strong>
          {free.length ? (
            <div className="grid grid-cols-2 gap-2.5 pt-2.5">
              {free.map((person) => (
                <button
                  key={person.id}
                  type="button"
                  aria-pressed={person.id === choice}
                  disabled={saving}
                  onClick={() => setChoice(person.id)}
                  className={`min-h-[58px] rounded-[14px] border-2 leading-tight ${
                    person.id === choice ? "border-brand bg-soft" : "border-line bg-white"
                  }`}
                >
                  <strong>{person.name}</strong>
                  <span className="block text-sm text-grey">Free then</span>
                </button>
              ))}
            </div>
          ) : (
            <p className="pt-1 text-grey">Everyone is busy at this time. Call the customer to agree another one.</p>
          )}
        </fieldset>
      )}

      {error && (
        <p role="alert" className="pt-3 text-danger">
          {error}
        </p>
      )}
      {next ? (
        <>
          <Button
            look="fill"
            disabled={saving || next.blocked}
            onClick={() => save(next.call)}
            className="mt-3 min-h-[52px] w-full"
          >
            {next.words}
          </Button>
          <div className="flex flex-wrap items-center gap-x-5 pt-2">
            <TextButton className="text-brand" disabled={saving} onClick={() => onEdit(request)}>
              Edit
            </TextButton>
            {request.technician && (
              <TextButton className="text-brand" onClick={() => setReassigning(!reassigning)}>
                {reassigning ? "Keep technician" : "Change technician"}
              </TextButton>
            )}
            <TextButton
              className="ml-auto text-danger"
              disabled={saving}
              onClick={() => (sure ? save(() => owner.setStatus(id, "cancelled", version)) : setSure(true))}
            >
              {sure ? "Press again to cancel it" : "Cancel request"}
            </TextButton>
          </div>
        </>
      ) : (
        <p className="border-t border-line pt-3.5 text-grey">{ENDED[request.status]}</p>
      )}
    </Frame>
  );
}

function Frame({ children }) {
  return (
    <aside aria-label="Selected request" className="rounded-[18px] border border-line bg-white p-5">
      {children}
    </aside>
  );
}

function Detail({ icon, children }) {
  return (
    <li className="flex gap-2.5">
      <span className="text-brand">
        <Icon name={icon} />
      </span>
      <span className="min-w-0 break-words">{children}</span>
    </li>
  );
}

function Line({ name, value }) {
  return (
    <div className="flex justify-between gap-3 py-1">
      <dt className="min-w-0 break-words">{name}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function TextButton({ className = "", ...props }) {
  return <button type="button" className={`min-h-11 font-semibold disabled:opacity-60 ${className}`} {...props} />;
}
