"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Button from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import Icon from "@/components/ui/Icon";
import Panel from "@/components/ui/Panel";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { amount, phone, rupees, when } from "@/lib/format";

/** One request, with the one thing to do next. onChange runs after every change, and onEdit gets the request. */
export default function RequestPanel({ id, onChange, onEdit }) {
  const [request, setRequest] = useState(null);
  const [free, setFree] = useState([]);
  const [choice, setChoice] = useState(null); // a technician's id
  const [reassigning, setReassigning] = useState(false);
  const [sure, setSure] = useState(false); // Cancel was pressed, and asks once more
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);

  const [said, setSaid] = useState(null); // what the customer first asked for

  const conversationId = request?.conversation_id;
  useEffect(() => {
    if (!conversationId) return;
    let current = true;
    owner.chat(conversationId).then(
      ({ messages }) => current && setSaid(messages.find((message) => message.sender === "customer" && !message.tap)?.text),
      () => {}, // the request is complete without it
    );
    return () => {
      current = false;
    };
  }, [conversationId]);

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
      <Panel aria-label="Request details" className="p-6">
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
      </Panel>
    );
  }

  const { booking, customer, order_items: items, next_step: step, status, technician, version } = request;
  const choosing = step === "assign" || reassigning;
  const chosen = free.find((person) => person.id === choice);
  return (
    <Panel aria-label="Request details" className="animate-in p-5 sm:p-6">
      <div className="flex items-center gap-4">
        <Drawing skill={booking?.skill} name={booking?.service_name ?? items[0]?.product_name} size={60} />
        <div className="min-w-0 flex-1 leading-[1.35]">
          <h2 className="text-xl font-medium tracking-[-0.025em] break-words">{customer.name}</h2>
          <p className="text-grey tabular-nums">Number {request.reference}</p>
        </div>
        <Link
          href={`/owner/chats?id=${request.conversation_id}`}
          aria-label={`Chat with ${customer.name}`}
          title="Open the chat"
          className="-mr-2 grid size-11 flex-none place-items-center rounded-full text-grey"
        >
          <Icon name="chat" />
        </Link>
      </div>
      {said && <p className="mt-[18px] line-clamp-4 rounded-2xl bg-soft px-[15px] py-[11px] leading-[1.45] break-words">{said}</p>}

      <ul className="py-3">
        <Fact icon="calendar">{booking ? when(booking.start_at) : "Delivery"}</Fact>
        <Fact icon="pin">
          {customer.address}, {customer.area}
        </Fact>
        <Fact icon="phone">
          <a href={`tel:${customer.phone}`} className="underline-offset-4 hover:underline">
            {phone(customer.phone)}
          </a>
        </Fact>
      </ul>

      <dl className="border-y border-line py-3">
        {booking && (
          <Line name={booking.problem ? `${booking.service_name}, ${booking.problem}` : booking.service_name} value={amount(booking.price)} />
        )}
        {booking && <Line name="Visit fee" value={amount(booking.visit_fee)} />}
        {items.map((item) => (
          <Line
            key={item.product_id}
            name={item.quantity > 1 ? `${item.product_name} x ${item.quantity}` : item.product_name}
            value={amount(item.line_total)}
          />
        ))}
        <div className="flex items-baseline justify-between pt-2">
          <dt>Total</dt>
          <dd className="text-2xl font-medium tracking-[-0.03em] tabular-nums">{rupees(request.total)}</dd>
        </div>
      </dl>

      <div className="pt-3.5">
        {choosing && status === "confirmed" && (
          <fieldset disabled={saving}>
            <legend className="pb-2.5">Who should go?</legend>
            {free.length ? (
              <div className="grid grid-cols-2 gap-2 pb-2.5">
                {free.map((person) => (
                  <button
                    key={person.id}
                    type="button"
                    aria-pressed={person.id === choice}
                    onClick={() => setChoice(person.id)}
                    className={`min-h-[60px] rounded-xl border bg-white px-3.5 py-2 text-left leading-[1.35] ${
                      person.id === choice ? "border-ink ring-1 ring-ink ring-inset" : "border-field"
                    }`}
                  >
                    <strong className="block">{person.name}</strong>
                    <span className="text-sm text-grey">{person.id === technician?.id ? "Going now" : "Free then"}</span>
                  </button>
                ))}
              </div>
            ) : (
              <p className="pb-2.5 text-grey">Everyone is busy at this time. Edit the time, or call the customer.</p>
            )}
          </fieldset>
        )}
        {choosing && free.length > 0 && (
          <Main
            disabled={saving || !chosen || chosen.id === technician?.id}
            onClick={() => save(() => owner.assign(id, choice, version))}
          >
            {chosen ? `Send ${chosen.name}` : "Choose somebody"}
          </Main>
        )}
        {!choosing && status === "confirmed" && technician && <p className="pb-3">{technician.name} is going.</p>}
        {!choosing && step === "pack" && (
          <Main disabled={saving} onClick={() => save(() => owner.pack(id, version))}>
            Mark packed
          </Main>
        )}
        {!choosing && step === "finish" && (
          <Main disabled={saving} onClick={() => save(() => owner.setStatus(id, "completed", version))}>
            Mark finished
          </Main>
        )}
        {status !== "confirmed" && (
          <p className="flex items-center gap-2.5">
            <Icon name={status === "completed" ? "check" : "close"} size={19} className={status === "completed" ? "text-good" : "text-grey"} />
            {status === "completed" ? "Finished" : "Cancelled"}
          </p>
        )}
        {error && (
          <p role="alert" className="pt-3 text-danger">
            {error}
          </p>
        )}

        {status === "confirmed" && !sure && (
          <div className="-mx-3 -mb-2.5 flex flex-wrap pt-2.5">
            <Button look="text" disabled={saving} onClick={() => onEdit(request)}>
              Edit
            </Button>
            {technician && (
              <Button look="text" disabled={saving} onClick={() => setReassigning(!reassigning)}>
                {reassigning ? `Keep ${technician.name}` : "Change technician"}
              </Button>
            )}
            <Button look="text" disabled={saving} onClick={() => setSure(true)} className="ml-auto">
              Cancel request
            </Button>
          </div>
        )}
        {sure && (
          <div className="mt-3.5 border-t border-line pt-4">
            <p className="pb-3">Cancel this request? The time and the stock are free again, and {customer.name} sees it in the chat.</p>
            <div className="flex gap-2">
              <Button look="fill" className="flex-1" disabled={saving} onClick={() => setSure(false)}>
                Keep it
              </Button>
              <Button className="flex-1 text-danger" disabled={saving} onClick={() => save(() => owner.setStatus(id, "cancelled", version))}>
                Cancel request
              </Button>
            </div>
          </div>
        )}
      </div>
    </Panel>
  );
}

function Main(props) {
  return <Button look="fill" className="min-h-12 w-full" {...props} />;
}

function Fact({ icon, children }) {
  return (
    <li className="flex gap-[11px] py-1.5">
      <Icon name={icon} size={18} className="mt-0.5 text-grey" />
      <span className="min-w-0 flex-1 break-words">{children}</span>
    </li>
  );
}

function Line({ name, value }) {
  return (
    <div className="flex justify-between gap-3 py-1">
      <dt className="min-w-0 break-words">{name}</dt>
      <dd className="tabular-nums">{value}</dd>
    </div>
  );
}
