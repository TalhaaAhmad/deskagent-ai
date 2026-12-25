"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import ChangeCard from "@/components/chat/ChangeCard";
import ChatHeader from "@/components/chat/ChatHeader";
import Composer from "@/components/chat/Composer";
import Confirmed from "@/components/chat/Confirmed";
import DetailsForm, { DETAILS_FORM } from "@/components/chat/DetailsForm";
import MessageBubble from "@/components/chat/MessageBubble";
import Suggestions from "@/components/chat/Suggestions";
import Summary from "@/components/chat/Summary";
import TimePicker from "@/components/chat/TimePicker";
import Welcome from "@/components/chat/Welcome";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { customer } from "@/lib/api";
import { savedChat, saveChat } from "@/lib/chat";
import { day, rupees, time } from "@/lib/format";

const LOOK_WITH_PERSON = 3000;
const LOOK_WITH_AI = 10000;
const PLACEHOLDERS = { home: "Ya yahan likhein...", confirmed: "Kuch aur chahiye?", talk: "Message likhein" };
const NOTHING_SHOWN = { days: [], draft: null, change: null, suggestions: [], form: false };

async function openChat() {
  const saved = savedChat();
  if (saved) {
    try {
      return { chat: saved, ...(await customer.getChat(saved)) };
    } catch (problem) {
      if (problem.code !== "not_found") throw problem;
    }
  }
  const { id, token, ...started } = await customer.startChat();
  saveChat({ id, token });
  return { chat: { id, token }, request: null, ...NOTHING_SHOWN, ...started };
}

// Shared, because React can run the first effect twice, and that must not start two chats.
let opening = null;

function openOnce() {
  opening ??= Promise.all([openChat(), customer.catalogue()])
    .then(([opened, catalogue]) => ({ ...opened, catalogue }))
    .finally(() => {
      opening = null;
    });
  return opening;
}

/** Add messages from the server. A message we showed before it was saved is replaced by the saved one. */
function merge(old, incoming) {
  const known = new Set(old.map((message) => message.id));
  const fresh = incoming.filter((message) => !known.has(message.id));
  const kept = old.filter(
    (message) => !(message.unsaved && fresh.some((saved) => saved.sender === "customer" && saved.text === message.text)),
  );
  return [...kept, ...fresh];
}

const lastSavedId = (messages) => Math.max(0, ...messages.filter((m) => !m.unsaved).map((m) => m.id));

/** What to show under the messages. The AI chooses it. went is a step the customer opened with a button. */
function stepOf({ state, change, request, form, messages }, went) {
  if (state === "handed_over") return "talk";
  if (went) return went;
  if (state === "confirmed") return request ? "confirmed" : "talk";
  if (state === "reviewing") return "summary";
  if (state === "reviewing_change" && change) return "change";
  if (state === "choosing_slot") return "time";
  if (form) return "details";
  return messages.some((message) => message.sender === "customer") ? "talk" : "home";
}

export default function ChatPage() {
  const [screen, setScreen] = useState(null); // { chat, catalogue, messages, state, days, draft, change, suggestions, form, request }
  const [went, setWent] = useState(null);
  const [picked, setPicked] = useState({}); // { date, startAt } before the customer keeps it
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [doing, setDoing] = useState(null); // what the AI is doing now, in a few words
  const [error, setError] = useState(null); // { message, fields, retry, aiIsOff }
  const [attempt, setAttempt] = useState(0);
  const thread = useRef(null);

  useEffect(() => {
    let current = true;
    openOnce()
      .then((opened) => current && setScreen(opened))
      .catch((problem) => current && setError({ message: problem.message, retry: "open" }));
    return () => {
      current = false;
    };
  }, [attempt]);

  // A person can take over at any time, so look for their messages. More often once they have the chat.
  const withPerson = screen?.state === "handed_over";
  const chat = screen?.chat;
  const started = screen?.messages.some((message) => message.sender === "customer") ?? false;
  const lastId = screen ? lastSavedId(screen.messages) : 0;
  useEffect(() => {
    if (!started || busy) return;
    let current = true; // false once the customer does something, so an old answer never replaces a new one
    const timer = setInterval(
      () => {
        if (document.hidden) return;
        customer
          .getChat(chat, lastId)
          .then(({ messages, id: _, ...rest }) => {
            if (current) setScreen((old) => ({ ...old, ...rest, messages: merge(old.messages, messages) }));
          })
          .catch(() => {}); // the next try may work
      },
      withPerson ? LOOK_WITH_PERSON : LOOK_WITH_AI,
    );
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [started, busy, withPerson, chat, lastId]);

  /** Show an answer from the server. */
  function show({ message, request, ...shown }) {
    setWent(null);
    setPicked({});
    setScreen((old) => ({
      ...old,
      ...NOTHING_SHOWN,
      ...shown,
      request: request ?? old.request,
      messages: message ? merge(old.messages, [message]) : old.messages,
    }));
    showNewest();
  }

  /** Also after the customer scrolled up. The thread is reversed, so its end is at 0. */
  function showNewest() {
    requestAnimationFrame(() => thread.current?.scrollTo({ top: 0 }));
  }

  async function deliver(message) {
    setBusy(true);
    setError(null);
    try {
      show(await customer.sendMessage(chat, message, setDoing));
    } catch (problem) {
      if (problem.status === 0 || problem.status >= 500) {
        setError({ message: problem.message, retry: message, aiIsOff: problem.code === "ai_unavailable" }); // the same id, so it is never saved twice
      } else {
        // Nothing was saved. Give the customer their words back.
        setScreen((old) => ({ ...old, messages: old.messages.filter((m) => m.id !== message.client_message_id) }));
        if (!message.action) setText(message.text);
        setWent(null);
        setError({ message: problem.message, fields: problem.fields });
      }
    }
    setDoing(null);
    setBusy(false);
  }

  /** action is what the customer tapped. Without it, the AI answers the words. */
  function send(words, action = null) {
    const message = { client_message_id: crypto.randomUUID(), text: words, action };
    const shown = { id: message.client_message_id, sender: "customer", text: words, unsaved: true };
    setScreen((old) => ({ ...old, messages: [...old.messages, shown] }));
    if (!action) setText("");
    // Make room for what the AI is doing. The form stays, because a mistake is shown in it.
    if (!action || action.type === "choose_slot") setWent("talk");
    showNewest();
    deliver(message);
  }

  async function run(call) {
    setBusy(true);
    setError(null);
    try {
      show(await call());
    } catch (problem) {
      if (problem.data?.state) {
        const { error: _, ...shown } = problem.data;
        show(shown);
      }
      setError({ message: problem.message });
    }
    setBusy(false);
  }

  function retry() {
    if (error.retry === "open") {
      setError(null);
      setAttempt(attempt + 1);
    } else {
      deliver(error.retry);
    }
  }

  function goTo(step) {
    setWent(step);
    setError(null);
  }

  const changeTime = () => send("Waqt badalna hai", { type: "change_time" });
  const step = screen ? stepOf(screen, went) : null;
  const { draft, change, days, request, suggestions = [], messages = [] } = screen ?? {};

  // The day and time shown as chosen: what was tapped, or else the draft's own time.
  const saved = draft?.booking?.start_at;
  const offered = (days ?? []).filter((option) => option.slots.length);
  const date = picked.date ?? (offered.find((option) => option.slots.some((s) => s.start_at === saved)) ?? offered[0])?.date;
  const chosenDay = offered.find((option) => option.date === date);
  const startAt = chosenDay?.slots.find((slot) => slot.start_at === (picked.startAt ?? saved))?.start_at;

  // A mistake in the form is shown once, beside its field, in the customer's language.
  const wrongFields = step === "details" ? Object.keys(error?.fields ?? {}) : [];
  const formErrors = Object.fromEntries(wrongFields.map((field) => [field, error.message]));

  const notice = (
    <>
      {busy && (
        <p role="status" className="flex items-center gap-2.5 text-grey">
          <span aria-hidden="true" className="size-2.5 animate-pulse rounded-full bg-focus" />
          {doing ?? "Thora intezar karein"}
        </p>
      )}
      {error && !wrongFields.length && (
        <div role="alert" className="flex flex-wrap items-center gap-3">
          <p className="text-danger">{error.message}</p>
          {error.retry && !busy && <Button onClick={retry}>Dobara koshish karein</Button>}
          {error.aiIsOff && (
            <Link href="/form?chat=off" className="font-semibold text-brand underline underline-offset-4">
              Form se booking karein
            </Link>
          )}
        </div>
      )}
    </>
  );

  const confirmChange = () => run(() => customer.confirmChange(chat, change.id));

  // Each step has one main button. The customer can always write instead.
  const mainButton = {
    details: (
      <Button look="fill" type="submit" form={DETAILS_FORM} disabled={busy} className="min-h-[52px] w-full">
        Aage barhein
      </Button>
    ),
    time: (
      <Button
        look="fill"
        disabled={busy || !startAt}
        onClick={() =>
          send(`${day(startAt)}, ${time(startAt)}`, { type: "choose_slot", start_at: startAt })
        }
        className="min-h-[52px] w-full"
      >
        {startAt ? `${day(startAt)}, ${time(startAt)} rakhein` : "Pehle waqt chunein"}
      </Button>
    ),
    summary: draft && (
      <Button
        look="fill"
        disabled={busy || draft.missing.length > 0}
        onClick={() => run(() => customer.confirmDraft(chat, draft.id, draft.version))}
        className="min-h-[54px] w-full"
      >
        <Icon name="check" />
        Confirm, {rupees(draft.total)}
      </Button>
    ),
    change:
      change?.type === "cancel" ? (
        <>
          <Button look="fill" disabled={busy} onClick={() => send("Rehne dein, cancel na karein")} className="min-h-[52px] w-full">
            {change.old_start_at ? "Booking" : "Order"} rehne dein
          </Button>
          <TextButton disabled={busy} onClick={confirmChange} className="text-danger">
            Haan, cancel karein
          </TextButton>
        </>
      ) : (
        <>
          <Button look="fill" disabled={busy} onClick={confirmChange} className="min-h-[52px] w-full">
            Waqt badal dein
          </Button>
          <TextButton disabled={busy} onClick={() => send("Purana waqt rehne dein")} className="text-brand">
            Purana waqt rehne dein
          </TextButton>
        </>
      ),
  }[step];

  return (
    <div className="mx-auto flex h-dvh max-w-[600px] flex-col bg-page">
      <ChatHeader
        home={step === "home" || withPerson}
        withPerson={withPerson}
        busy={busy || !screen}
        onBack={withPerson || !step || step === "home" ? undefined : () => goTo("home")}
        onPerson={() => run(() => customer.askForPerson(chat))}
      />

      {!screen && <div className="flex-1 p-4 text-grey">{error ? notice : "Khul raha hai"}</div>}

      {step === "home" && (
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Welcome
            services={screen.catalogue.services}
            busy={busy}
            onAsk={(words) => send(words)}
            onBooking={() => (request ? goTo("confirmed") : send("Meri booking ke bare mein poochna hai"))}
            onChat={started ? () => goTo(null) : undefined}
          />
          <div className="px-4 pb-4">{notice}</div>
        </main>
      )}

      {step === "confirmed" && (
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Confirmed request={request} busy={busy} onAsk={(words) => send(words)} />
          <div className="px-4 pb-4">{notice}</div>
        </main>
      )}

      {["talk", "details", "time", "summary", "change"].includes(step) && (
        // Reversed, so the newest message stays in view without any script.
        <main ref={thread} className="flex min-h-0 flex-1 flex-col-reverse overflow-y-auto">
          <div className="mb-auto flex flex-col gap-3 px-4 py-[18px]">
            <div role="log" aria-label="Messages" className="flex flex-col gap-3">
              {messages.map((message) => (
                <MessageBubble key={message.id} sender={message.sender}>
                  {message.text}
                </MessageBubble>
              ))}
            </div>
            {step === "details" && (
              <DetailsForm
                key={draft.id}
                draft={draft}
                areas={screen.catalogue.areas}
                errors={formErrors}
                onSave={(details, problem) =>
                  send([details.name, details.phone, details.address, details.area, problem].filter(Boolean).join(", "), {
                    type: "details",
                    customer: details,
                    problem,
                  })
                }
              />
            )}
            {step === "time" && (
              <TimePicker
                days={days}
                date={date}
                startAt={startAt}
                busy={busy}
                onDate={(chosen) => setPicked({ date: chosen })}
                onTime={(chosen) => setPicked({ date, startAt: chosen })}
              />
            )}
            {step === "summary" && (
              <Summary
                draft={draft}
                busy={busy}
                onChangeTime={changeTime}
                onQuantity={(item, quantity) =>
                  send(`${item.product_name} x ${quantity}`, {
                    type: "set_quantity",
                    product_id: item.product_id,
                    quantity,
                  })
                }
              />
            )}
            {step === "change" && <ChangeCard change={change} busy={busy} onAsk={(words) => send(words)} />}
            {withPerson && !busy && messages.at(-1)?.sender !== "person" && (
              <p className="text-grey">A person will contact you</p>
            )}
            {notice}
          </div>
        </main>
      )}

      {screen && (
        <footer className="flex flex-col gap-2 border-t border-line bg-white px-4 pt-3 pb-5">
          {mainButton}
          {step === "talk" && !busy && suggestions.length > 0 && (
            <Suggestions words={suggestions} busy={busy} onPick={(words) => send(words)} />
          )}
          <Composer
            text={text}
            placeholder={PLACEHOLDERS[step] ?? "Ya likh kar batayein"}
            busy={busy}
            onChange={setText}
            onSend={(words) => send(words)}
          />
        </footer>
      )}
    </div>
  );
}

function TextButton({ className, ...props }) {
  return (
    <button
      type="button"
      className={`min-h-11 self-center px-3 font-semibold disabled:opacity-60 ${className}`}
      {...props}
    />
  );
}
