"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { OrdersCard } from "@/components/owner/AnswerCards";
import { useAssistant } from "@/components/owner/Assistant";
import { nameOf } from "@/components/owner/ChatList";
import DayTimeline from "@/components/owner/DayTimeline";
import { SignOut } from "@/components/owner/OwnerNav";
import AskBox from "@/components/ui/AskBox";
import Button, { ButtonLink } from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import Pill from "@/components/ui/Pill";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { ideas } from "@/lib/assistant";
import { BUSINESS } from "@/lib/brand";
import { inShort } from "@/lib/day";
import { ago, longDay, moveDate, noon, whenInText } from "@/lib/format";

const LOOK_EVERY = 15000;
const PAGE = "mx-auto max-w-[960px] px-5 pt-[26px] pb-10 md:px-10 md:pt-10 md:pb-12";

export default function HomePage() {
  const [date, setDate] = useState(null); // the day of the visits. null is today
  const [loaded, setLoaded] = useState(null); // { today, day, now }
  const [sent, setSent] = useState(null); // the last one, to undo: { id, version, name, who, note, skill }
  const [showOrders, setShowOrders] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null); // the page can't load
  const [problem, setProblem] = useState(null); // a button didn't work
  const [attempt, setAttempt] = useState(0);

  // Load now, after every change, and again until the page closes. It stops while a button works.
  useEffect(() => {
    if (busy) return;
    let current = true;
    let timer;
    async function look() {
      if (!document.hidden) {
        try {
          const [today, other] = await Promise.all([owner.today(), date && owner.today(date)]);
          if (!current) return;
          setLoaded({ today, day: other || today, now: Date.now() });
          setError(null);
        } catch (failed) {
          if (!current) return;
          setError(failed.message);
        }
      }
      timer = setTimeout(look, LOOK_EVERY);
    }
    look();
    const again = () => setAttempt((n) => n + 1);
    window.addEventListener(OWNER_CHANGED, again);
    return () => {
      current = false;
      clearTimeout(timer);
      window.removeEventListener(OWNER_CHANGED, again);
    };
  }, [date, attempt, busy]);

  /** The page loads again after every button, also when it didn't work, so it shows what is true now. */
  async function run(call) {
    setBusy(true);
    setProblem(null);
    setSent(null);
    try {
      await call();
      window.dispatchEvent(new Event(OWNER_CHANGED));
    } catch (failed) {
      setProblem(failed.message);
    }
    setBusy(false);
  }

  const send = (visit) =>
    run(async () => {
      const [person] = visit.free;
      const { version } = await owner.assign(visit.id, person.id, visit.version);
      const { id, skill, summary, customer_name: who, start_at: at } = visit;
      setSent({ id, version, name: person.name, who, skill, summary, note: noteOf(visit), at });
    });

  const retry = <Failed message={error} onRetry={() => setAttempt(attempt + 1)} />;
  if (!loaded) return <div className={PAGE}>{error ? retry : <p className="text-grey">Loading the day</p>}</div>;

  const { today, day, now } = loaded;
  const { to_assign: toAssign, orders_to_pack: orders, waiting_chats: chats } = today;
  const calm = !chats.length && !toAssign.length && !orders.length && !sent;
  const go = (days) => setDate(moveDate(date ?? day.date, days));
  return (
    <div className={PAGE}>
      <h1 className="text-[28px] leading-[1.15] font-medium tracking-[-0.035em] md:text-[32px]">{longDay(noon(today.date))}</h1>
      <p className="pt-2 text-grey md:text-base">{inShort(today, now)}</p>
      <Ask />
      {error && <div className="pt-6">{retry}</div>}

      <section className="pt-[30px] md:pt-10">
        <h2 className="pb-3 text-[17px] font-medium tracking-[-0.015em]">Needs you</h2>
        {problem && (
          <p role="alert" className="pb-3 text-danger">
            {problem}
          </p>
        )}
        {calm && <p className="border-t border-line pt-3.5 text-grey">Nothing is waiting for you.</p>}
        {chats.map((chat) => (
          <WaitingChat key={chat.id} chat={chat} />
        ))}
        {sent && (
          <Item picture={<Drawing skill={sent.skill} name={sent.summary} size={40} />} title={`${sent.name} is going to ${sent.who} ${whenInText(sent.at)}`} note={sent.note}>
            <Button look="text" disabled={busy} onClick={() => run(() => owner.assign(sent.id, null, sent.version))}>
              Undo
            </Button>
          </Item>
        )}
        {toAssign.map((visit) => (
          <Item
            key={visit.id}
            picture={<Drawing skill={visit.skill} name={visit.summary} size={40} />}
            title={`${visit.customer_name} has no technician ${whenInText(visit.start_at)}`}
            note={noteOf(visit)}
          >
            {visit.free.length ? (
              <Button disabled={busy} onClick={() => send(visit)}>
                Send {visit.free[0].name}
              </Button>
            ) : (
              <ButtonLink as={Link} href={`/owner/requests?id=${visit.id}`}>
                Nobody is free
              </ButtonLink>
            )}
          </Item>
        ))}
        {orders.length > 0 && (
          <>
            <Item
              picture={<Drawing name={orders[0].parts} size={40} />}
              title={`${orders.length} ${orders.length === 1 ? "order" : "orders"} to pack`}
              note={orders.map((order) => order.parts).join(", ")}
            >
              <Button aria-expanded={showOrders} onClick={() => setShowOrders(!showOrders)}>
                {showOrders ? "Hide orders" : "Show orders"}
              </Button>
            </Item>
            {showOrders && (
              <div className="@container pb-4">
                <OrdersCard key={orders.map((order) => order.id).join()} orders={orders} />
              </div>
            )}
          </>
        )}
      </section>

      <section aria-labelledby="visits" className="pt-[30px] md:pt-10">
        <div className="flex flex-wrap items-center gap-x-[18px] gap-y-1 pb-2 md:pb-4">
          <h2 id="visits" className="text-[17px] font-medium tracking-[-0.015em]">
            {day.is_today ? "Today's visits" : longDay(noon(day.date))}
          </h2>
          <span className="hidden flex-1 text-grey lg:inline">
            {day.is_today ? "Black is happening now, grey is finished" : inShort(day, now)}
          </span>
          <span className="-mr-2.5 ml-auto flex items-center">
            {!day.is_today && (
              <Button look="text" onClick={() => setDate(null)}>
                Today
              </Button>
            )}
            <IconButton icon="back" label="The day before" onClick={() => go(-1)} />
            <IconButton icon="forward" label="The day after" onClick={() => go(1)} />
          </span>
        </div>
        {!day.visits.length && <p className="border-t border-line py-3.5 text-grey md:hidden">{inShort(day, now)}</p>}
        <DayTimeline day={day} now={now} />
      </section>
      {/* The menu of a phone has no room for it. */}
      <SignOut className="mt-8 md:hidden" />
    </div>
  );
}

const noteOf = (visit) => `${visit.summary}, ${visit.area}`;

function waited(chat) {
  const time = ago(chat.waiting_since);
  return time === "now" ? "Just now" : `Waiting ${time}`;
}

/** Asking here goes on in the assistant's chat. */
function Ask() {
  const { ask } = useAssistant();
  const [text, setText] = useState("");
  const send = (words) => {
    setText("");
    ask(words);
  };
  return (
    <div className="pt-5 md:pt-[26px]">
      <AskBox label={`Ask or tell ${BUSINESS}`} sendLabel="Send" placeholder="Ask, or say what to do" value={text} onChange={setText} onSend={send} />
      <div role="group" aria-label="Things to ask" className="no-bar -mx-5 flex gap-2 overflow-x-auto px-5 pt-3 pb-px md:mx-0 md:flex-wrap md:px-0 md:pt-3.5">
        {ideas({}).ask.map((question) => (
          <Pill key={question} onClick={() => send(question)}>
            {question}
          </Pill>
        ))}
      </div>
    </div>
  );
}

function WaitingChat({ chat }) {
  const { prepared, review } = useAssistant();
  const ready = prepared.find((item) => item.conversation_id === chat.id);
  const name = nameOf(chat);
  const danger = chat.handover_reason === "danger";
  const words = danger ? `“${chat.last_message}”` : (chat.handover_summary ?? chat.last_message);
  return (
    <Item
      picture={<Icon name={danger ? "warning" : "chat"} size={24} className={danger ? "text-danger" : "text-grey"} />}
      title={danger ? `${name} may be in danger` : `${name} is waiting for you`}
      note={`${words} ${waited(chat)}.${danger ? " The AI has stopped." : ""}`}
    >
      <span className="flex flex-none flex-wrap gap-2">
        {ready && (
          <Button title={ready.text} onClick={() => review(ready)}>
            Review {danger ? "reply" : "plan"}
          </Button>
        )}
        <ButtonLink as={Link} href={`/owner/chats?id=${chat.id}`} look={danger ? "fill" : "line"}>
          {danger ? `Reply${chat.customer_name ? ` to ${chat.customer_name}` : ""}` : "Open chat"}
        </ButtonLink>
      </span>
    </Item>
  );
}

/** On a phone the button goes below the words. */
function Item({ picture, title, note, children }) {
  return (
    <div className="flex items-start gap-3.5 border-t border-line py-3.5 sm:items-center">
      <span className="grid w-10 flex-none place-items-center pt-1 sm:pt-0">{picture}</span>
      <div className="flex min-w-0 flex-1 flex-col items-start gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0 leading-[1.4]">
          <strong className="break-words">{title}</strong>
          <p className="line-clamp-3 break-words text-grey">{note}</p>
        </div>
        {children}
      </div>
    </div>
  );
}

function Failed({ message, onRetry }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-4">
      <p className="text-danger">{message}</p>
      <Button onClick={onRetry}>Try again</Button>
    </div>
  );
}
