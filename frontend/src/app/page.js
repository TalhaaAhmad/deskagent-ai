"use client";

import { useEffect, useState } from "react";
import ChatHeader from "@/components/chat/ChatHeader";
import Composer from "@/components/chat/Composer";
import Confirmed from "@/components/chat/Confirmed";
import DetailsForm, { DETAILS_FORM } from "@/components/chat/DetailsForm";
import MessageBubble from "@/components/chat/MessageBubble";
import Summary from "@/components/chat/Summary";
import TimePicker from "@/components/chat/TimePicker";
import Welcome from "@/components/chat/Welcome";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { customer } from "@/lib/api";
import { day, rupees, time } from "@/lib/format";

const SAVED_CHAT = "deskagent-chat";
const LOOK_WITH_PERSON = 3000;
const LOOK_WITH_AI = 10000;
const IN_THE_FORM = ["name", "phone", "area", "address"];

function savedChat() {
  try {
    return JSON.parse(localStorage.getItem(SAVED_CHAT));
  } catch {
    return null;
  }
}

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
  localStorage.setItem(SAVED_CHAT, JSON.stringify({ id, token }));
  return { chat: { id, token }, days: [], draft: null, request: null, ...started };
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

/** Which step to show. The server's state decides. went is a step the customer opened with a button. */
function stepOf({ state, draft, request, messages }, went) {
  if (state === "handed_over") return "talk";
  if (went) return went;
  if (state === "confirmed") return request ? "confirmed" : "talk";
  if (state === "reviewing") return "summary";
  if (state === "choosing_slot") return "time";
  if (draft?.missing.some((field) => IN_THE_FORM.includes(field))) return "details";
  return messages.some((message) => message.sender === "customer") ? "talk" : "home";
}

export default function ChatPage() {
  const [screen, setScreen] = useState(null); // { chat, catalogue, messages, state, days, draft, request }
  const [went, setWent] = useState(null);
  const [picked, setPicked] = useState({}); // { date, startAt } before the customer keeps it
  const [text, setText] = useState("");
  const [typing, setTyping] = useState(false); // the message box instead of a step's button
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null); // { message, fields, retry }
  const [attempt, setAttempt] = useState(0);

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
  function show({ message, state, days = [], draft = null, request }) {
    setWent(null);
    setPicked({});
    setTyping(false);
    setScreen((old) => ({
      ...old,
      state,
      days,
      draft,
      request: request ?? old.request,
      messages: message ? merge(old.messages, [message]) : old.messages,
    }));
  }

  async function deliver(message) {
    setBusy(true);
    setError(null);
    try {
      show(await customer.sendMessage(chat, message));
    } catch (problem) {
      if (problem.status === 0 || problem.status >= 500) {
        setError({ message: problem.message, retry: message }); // the same id, so it is never saved twice
      } else {
        // Nothing was saved. Give the customer their words back.
        setScreen((old) => ({ ...old, messages: old.messages.filter((m) => m.id !== message.client_message_id) }));
        if (!message.action) setText(message.text);
        setError({ message: problem.message, fields: problem.fields });
      }
    }
    setBusy(false);
  }

  /** action is what the customer tapped. Without it, the AI answers the words. */
  function send(words, action = null) {
    const message = { client_message_id: crypto.randomUUID(), text: words, action };
    const shown = { id: message.client_message_id, sender: "customer", text: words, unsaved: true };
    setScreen((old) => ({ ...old, messages: [...old.messages, shown] }));
    if (!action) {
      setText("");
      setWent("talk");
    }
    deliver(message);
  }

  async function run(call) {
    setBusy(true);
    setError(null);
    try {
      show(await call());
    } catch (problem) {
      if (problem.data?.state) show(problem.data);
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
    setTyping(false);
    setError(null);
  }

  const askTeam = (words) => send(words, { type: "to_person" });
  const changeTime = () => send("Waqt badalna hai", { type: "change_time" });
  const step = screen ? stepOf(screen, went) : null;
  const { draft, days, request, messages = [] } = screen ?? {};

  // The day and time shown as chosen: what was tapped, or else the draft's own time.
  const saved = draft?.booking?.start_at;
  const offered = (days ?? []).filter((option) => option.slots.length);
  const date = picked.date ?? (offered.find((option) => option.slots.some((s) => s.start_at === saved)) ?? offered[0])?.date;
  const chosenDay = offered.find((option) => option.date === date);
  const startAt = chosenDay?.slots.find((slot) => slot.start_at === (picked.startAt ?? saved))?.start_at;

  const back = {
    talk: () => goTo("home"),
    confirmed: () => goTo("home"),
    details: () => goTo("home"),
    time: () => goTo("details"),
    summary: draft?.booking ? changeTime : () => goTo("details"),
  }[step];

  // A mistake in the form is shown once, beside its field, in the customer's language.
  const wrongFields = step === "details" ? Object.keys(error?.fields ?? {}) : [];
  const formErrors = Object.fromEntries(wrongFields.map((field) => [field, error.message]));

  const notice = (
    <>
      {busy && (
        <p role="status" className="text-grey">
          Thora intezar karein
        </p>
      )}
      {error && !wrongFields.length && (
        <div role="alert" className="flex flex-wrap items-center gap-3">
          <p className="text-danger">{error.message}</p>
          {error.retry && !busy && <Button onClick={retry}>Dobara koshish karein</Button>}
        </div>
      )}
    </>
  );

  // Each step has one main button. The message box is always one tap away.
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
  }[step];

  return (
    <div className="mx-auto flex h-dvh max-w-[600px] flex-col bg-page">
      <ChatHeader
        home={!back || withPerson}
        withPerson={withPerson}
        busy={busy || !screen}
        onBack={withPerson ? undefined : back}
        onPerson={() => run(() => customer.askForPerson(chat))}
      />

      {!screen && <div className="flex-1 p-4 text-grey">{error ? notice : "Khul raha hai"}</div>}

      {step === "home" && (
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Welcome
            services={screen.catalogue.services}
            busy={busy}
            onAsk={(words) => send(words)}
            onBooking={() => (request ? goTo("confirmed") : askTeam("Meri booking ke bare mein baat karni hai"))}
            onChat={started ? () => goTo(null) : undefined}
          />
          <div className="px-4 pb-4">{notice}</div>
        </main>
      )}

      {step === "confirmed" && (
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Confirmed request={request} busy={busy} onAskTeam={askTeam} />
          <div className="px-4 pb-4">{notice}</div>
        </main>
      )}

      {["talk", "details", "time", "summary"].includes(step) && (
        // Reversed, so the newest message stays in view without any script.
        <main className="flex min-h-0 flex-1 flex-col-reverse overflow-y-auto">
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
            {withPerson && !busy && messages.at(-1)?.sender !== "person" && (
              <p className="text-grey">A person will contact you</p>
            )}
            {notice}
          </div>
        </main>
      )}

      {screen && (
        <footer className="flex flex-col gap-2 border-t border-line bg-white px-4 pt-3 pb-5">
          {mainButton && !typing ? (
            <>
              {mainButton}
              <button
                type="button"
                onClick={() => setTyping(true)}
                className="min-h-11 self-center px-3 font-semibold text-brand"
              >
                Ya likh kar batayein
              </button>
            </>
          ) : (
            <Composer
              text={text}
              placeholder={step === "home" ? "Ya yahan likhein..." : step === "confirmed" ? "Kuch aur chahiye?" : "Message likhein"}
              busy={busy}
              autoFocus={typing}
              onChange={setText}
              onSend={(words) => send(words)}
            />
          )}
        </footer>
      )}
    </div>
  );
}
