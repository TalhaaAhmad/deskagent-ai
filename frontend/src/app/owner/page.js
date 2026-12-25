"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { nameOf } from "@/components/owner/ChatList";
import DayTimeline from "@/components/owner/DayTimeline";
import PageHeader from "@/components/owner/PageHeader";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import KindBadge from "@/components/ui/KindBadge";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { ago, longDay, moveDate, noon, rupees, whenInText } from "@/lib/format";

const LOOK_EVERY = 15000;
const LINK = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-[18px] font-semibold whitespace-nowrap";

function summary({ counts, technicians }) {
  const { visits, unassigned } = counts;
  if (!visits) return technicians.every((person) => person.off) ? "Everyone is off, and there are no visits" : "No visits yet";
  const all = `${visits} ${visits === 1 ? "visit" : "visits"}`;
  return unassigned ? `${all}, ${unassigned} ${unassigned === 1 ? "needs" : "need"} a technician` : `${all}, all with a technician`;
}

function names(people) {
  const all = people.map((person) => person.name);
  if (all.length < 2) return `${all[0]} is free`;
  return `${all.slice(0, -1).join(", ")} and ${all.at(-1)} are free`;
}

export default function TodayPage() {
  const [date, setDate] = useState(null); // null is today
  const [loaded, setLoaded] = useState(null); // { day, now }
  const [assigned, setAssigned] = useState(null); // the last one, to undo: { id, version, title, name }
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null); // the page can't load
  const [problem, setProblem] = useState(null); // a button didn't work
  const [attempt, setAttempt] = useState(0);

  // Load now, and again until the page closes. It stops while a button works.
  useEffect(() => {
    if (busy) return;
    let current = true;
    let timer;
    async function look() {
      if (!document.hidden) {
        try {
          const day = await owner.today(date);
          if (!current) return;
          setLoaded({ day, now: Date.now() });
          setError(null);
        } catch (failed) {
          if (!current) return;
          setError(failed.message);
        }
      }
      timer = setTimeout(look, LOOK_EVERY);
    }
    look();
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [date, attempt, busy]);

  /** The page loads again after every button, also when it didn't work, so it shows what is true now. */
  async function run(call) {
    setBusy(true);
    setProblem(null);
    setAssigned(null);
    try {
      await call();
      window.dispatchEvent(new Event(OWNER_CHANGED));
    } catch (failed) {
      setProblem(failed.message);
    }
    setBusy(false);
  }

  const assign = (visit) =>
    run(async () => {
      const [person] = visit.free;
      const { version } = await owner.assign(visit.id, person.id, visit.version);
      setAssigned({ id: visit.id, version, name: person.name, skill: visit.skill, title: titleOf(visit) });
    });

  if (!loaded) {
    return (
      <div className="px-4 pt-7 pb-10 sm:px-9">
        {error ? <Failed message={error} onRetry={() => setAttempt(attempt + 1)} /> : <p className="text-grey">Loading the day</p>}
      </div>
    );
  }

  const { day, now } = loaded;
  const { to_assign: toAssign, orders_to_pack: orders, waiting_chats: chats } = day;
  const danger = chats.filter((chat) => chat.handover_reason === "danger");
  const others = chats.filter((chat) => !danger.includes(chat));
  const go = (days) => setDate(moveDate(date ?? day.date, days));
  return (
    <div className="px-4 pt-7 pb-10 sm:px-9">
      <PageHeader title={longDay(noon(day.date))} note={summary(day)}>
        <div className="flex gap-2">
          <Button look="soft" aria-label="The day before" onClick={() => go(-1)}>
            <Icon name="back" size={20} />
          </Button>
          <Button look="soft" disabled={day.is_today} onClick={() => setDate(null)}>
            Today
          </Button>
          <Button look="soft" aria-label="The day after" onClick={() => go(1)}>
            <Icon name="forward" size={20} />
          </Button>
        </div>
      </PageHeader>

      {error && <Failed message={error} onRetry={() => setAttempt(attempt + 1)} />}
      <div className="flex flex-col gap-5">
        {danger.map((chat) => (
          <section
            key={chat.id}
            aria-label="Urgent"
            className="flex flex-wrap items-center gap-3.5 rounded-[18px] bg-warn px-5 py-4 text-warn-deep"
          >
            <span className="grid size-[46px] place-items-center rounded-[14px] bg-danger text-white">
              <Icon name="warning" />
            </span>
            <div className="min-w-0 flex-[1_1_260px] leading-snug">
              <strong className="line-clamp-2 text-[19px] break-words">{chat.last_message}</strong>
              <p>
                {nameOf(chat)}. Possible danger, {waited(chat)}
              </p>
            </div>
            <Link href={`/owner/chats?id=${chat.id}`} className={`${LINK} min-h-12 bg-danger text-white`}>
              <Icon name="chat" size={20} />
              Reply{chat.customer_name && ` to ${chat.customer_name}`}
            </Link>
          </section>
        ))}

        <DayTimeline day={day} now={now} />

        {problem && (
          <p role="alert" className="text-danger">
            {problem}
          </p>
        )}
        <div className="flex flex-wrap items-start gap-5">
          <Card title="To do next" empty={!toAssign.length && !others.length && !assigned && "Nothing is waiting for you."}>
            {assigned && (
              <Item badge={<KindBadge kind={assigned.skill} />} title={assigned.title} note={`${assigned.name} is going`}>
                <Button
                  look="soft"
                  className="min-h-11"
                  disabled={busy}
                  onClick={() => run(() => owner.assign(assigned.id, null, assigned.version))}
                >
                  Undo
                </Button>
              </Item>
            )}
            {toAssign.map((visit) => (
              <Item
                key={visit.id}
                badge={<KindBadge kind={visit.skill} />}
                title={titleOf(visit)}
                note={visit.free.length ? names(visit.free) : "Nobody is free then"}
              >
                {visit.free.length ? (
                  <Button look="fill" className="min-h-11" disabled={busy} onClick={() => assign(visit)}>
                    Assign {visit.free[0].name}
                  </Button>
                ) : (
                  <Link href={`/owner/requests?id=${visit.id}`} className={`${LINK} bg-soft text-brand`}>
                    Open
                  </Link>
                )}
              </Item>
            ))}
            {others.map((chat) => (
              <Item
                key={chat.id}
                badge={
                  <span className="grid size-11 flex-none place-items-center rounded-[14px] bg-electrical text-electrical-ink">
                    <Icon name="chat" />
                  </span>
                }
                title={chat.last_message}
                note={`${nameOf(chat)}, ${waited(chat)}`}
              >
                <Link href={`/owner/chats?id=${chat.id}`} className={`${LINK} bg-soft text-brand`}>
                  Open chat
                </Link>
              </Item>
            ))}
          </Card>

          <Card
            title={orders.length ? `${orders.length} ${orders.length === 1 ? "order" : "orders"} to pack` : "Orders to pack"}
            empty={!orders.length && "Everything is packed."}
          >
            {orders.map((order) => (
              <Item
                key={order.id}
                badge={<KindBadge name={order.parts} />}
                title={order.parts}
                note={`No. ${order.reference}, ${order.start_at ? `for the visit ${whenInText(order.start_at)}` : rupees(order.total)}`}
              >
                <Button
                  look="soft"
                  className="min-h-11"
                  disabled={busy}
                  aria-label={`${order.parts} for No. ${order.reference} is packed`}
                  onClick={() => run(() => owner.pack(order.id, order.version))}
                >
                  <Icon name="check" size={20} />
                  Packed
                </Button>
              </Item>
            ))}
          </Card>
        </div>
      </div>
    </div>
  );
}

const titleOf = (visit) => `${visit.summary}, ${whenInText(visit.start_at)}`;

function waited(chat) {
  const time = ago(chat.waiting_since);
  return time === "now" ? "just now" : `waiting ${time}`;
}

function Card({ title, empty, children }) {
  return (
    <section className="min-w-0 flex-[1_1_400px] rounded-[18px] border border-line bg-white px-5 pt-[18px] pb-2">
      <h2 className="pb-3.5 text-[19px] font-bold">{title}</h2>
      {empty ? <p className="border-t border-line py-3.5 text-grey">{empty}</p> : children}
    </section>
  );
}

function Item({ badge, title, note, children }) {
  return (
    <div className="flex flex-wrap items-center gap-3 border-t border-line py-[13px]">
      {badge}
      <div className="min-w-0 flex-[1_1_150px] leading-snug">
        <strong className="line-clamp-2 break-words">{title}</strong>
        <p className="text-[15px] text-grey">{note}</p>
      </div>
      {children}
    </div>
  );
}

function Failed({ message, onRetry }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-4 pb-5">
      <p className="text-danger">{message}</p>
      <Button onClick={onRetry}>Try again</Button>
    </div>
  );
}
