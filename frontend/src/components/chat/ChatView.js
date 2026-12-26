"use client";

import { useEffect, useRef, useState } from "react";
import Booking from "@/components/chat/Booking";
import Change from "@/components/chat/Change";
import ChatHeader from "@/components/chat/ChatHeader";
import Details from "@/components/chat/Details";
import { CallTeam, Danger, WithTeam } from "@/components/chat/Help";
import { Folded, Work } from "@/components/chat/Lines";
import Products from "@/components/chat/Products";
import Services from "@/components/chat/Services";
import Summary from "@/components/chat/Summary";
import Times from "@/components/chat/Times";
import Welcome from "@/components/chat/Welcome";
import AskBox from "@/components/ui/AskBox";
import Button from "@/components/ui/Button";
import Pill from "@/components/ui/Pill";
import VoiceNote from "@/components/ui/VoiceNote";
import { customer } from "@/lib/api";
import { forgetChat, savedChat, saveChat } from "@/lib/chat";
import { day, place, time } from "@/lib/format";
import { lastSavedId, merge, partOf, threadOf } from "@/lib/thread";
import { forgetSounds, keepSound, stopSound, useMicrophone } from "@/lib/voice";
import { CUSTOMER_WORDS } from "@/lib/voiceWords";

const LOOK_WITH_PERSON = 3000;
const LOOK_WITH_AI = 10000;
const NOTHING_SHOWN = { days: [], draft: null, change: null, suggestions: [], form: false, services: [], products: [] };

async function openChat(channel) {
  const saved = savedChat();
  if (saved) {
    try {
      return { chat: saved, ...(await customer.getChat(saved)) };
    } catch (problem) {
      if (problem.code !== "not_found") throw problem;
    }
  }
  const { id, token, ...started } = await customer.startChat(channel);
  saveChat({ id, token });
  return { chat: { id, token }, request: null, ...NOTHING_SHOWN, ...started };
}

// Shared, because React can run the first effect twice, and that must not start two chats.
let opening = null;

function openOnce(channel) {
  opening ??= Promise.all([openChat(channel), customer.catalogue()])
    .then(([opened, catalogue]) => ({ ...opened, catalogue }))
    .finally(() => {
      opening = null;
    });
  return opening;
}

/** The customer's chat. withoutAi: choose from lists instead of writing, as while the AI is down. */
export default function ChatView({ withoutAi = false }) {
  const [screen, setScreen] = useState(null); // { chat, catalogue, messages, state, days, draft, change, ..., request }
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [doing, setDoing] = useState(null); // what the AI is doing now, in a few words
  const [writing, setWriting] = useState(false); // words are on their way, so the part under them makes room
  const [down, setDown] = useState(withoutAi);
  const [error, setError] = useState(null); // { message, fields, retry }
  const [attempt, setAttempt] = useState(0);
  const thread = useRef(null);
  const microphone = useMicrophone();

  useEffect(() => {
    let current = true;
    openOnce(withoutAi ? "form" : "web")
      .then((opened) => current && setScreen(opened))
      .catch((problem) => current && setError({ message: problem.message, retry: "open" }));
    return () => {
      current = false;
    };
  }, [attempt, withoutAi]);

  const withPerson = screen?.state === "handed_over";
  const chat = screen?.chat;
  const started = screen?.messages.some((message) => message.sender === "customer") ?? false;
  const lastId = screen ? lastSavedId(screen.messages) : 0;

  // A person can take over at any time, so look for their messages. More often once they have the chat.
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

  useEffect(() => stopSound, []);

  // The thread starts at its end, but the list of jobs is read from the top.
  const onlyLists = withoutAi && screen !== null && !started;
  useEffect(() => {
    if (onlyLists) thread.current?.scrollTo({ top: -thread.current.scrollHeight });
  }, [onlyLists]);

  /** Also after the customer scrolled up. The thread is reversed, so its end is at 0. */
  function showNewest() {
    requestAnimationFrame(() => thread.current?.scrollTo({ top: 0, behavior: "smooth" }));
  }

  /** Show an answer from the server. said is what was tapped, as a message of the customer. */
  function show({ message, request, ...shown }, said = null) {
    setScreen((old) => ({
      ...old,
      ...NOTHING_SHOWN,
      ...shown,
      request: request ?? old.request,
      messages: merge(old.messages, [said, message].filter(Boolean)),
    }));
    showNewest();
  }

  /** message.sound is a recording that the server doesn't have yet. */
  async function deliver(message, said) {
    const { sound, client_message_id: id } = message;
    setBusy(true);
    setError(null);
    stopSound();
    try {
      if (sound) {
        setDoing("Aap ki baat suni ja rahi hai");
        message = { client_message_id: id, action: null, ...(await customer.record(chat, sound)) };
        setScreen((old) => ({ ...old, messages: old.messages.map((m) => (m.id === id ? { ...m, text: message.text } : m)) }));
        setDoing(null);
      }
      show(await customer.sendMessage(chat, message, setDoing), said);
    } catch (problem) {
      // A recording can't go back into the box, so it also waits here when there were too many.
      if (problem.status === 0 || problem.status >= 500 || (sound && problem.status === 429)) {
        setError({ message: problem.message, retry: message }); // the same id, so it is never saved twice
        if (problem.code === "ai_unavailable") setDown(true);
      } else {
        // Nothing was saved. Give the customer their words back.
        setScreen((old) => ({ ...old, messages: old.messages.filter((m) => m.id !== id) }));
        if (!message.action) setText(message.text ?? "");
        setError({ message: problem.message, fields: problem.fields });
      }
      showNewest();
    }
    setDoing(null);
    setWriting(false);
    setBusy(false);
  }

  const local = (id, words, tap) => ({ id, sender: "customer", text: words, tap, work: null, card: null, unsaved: true });

  /** The AI answers these words, or this recording. message is what the server gets. */
  function add(message, shown) {
    const id = crypto.randomUUID();
    setScreen((old) => ({ ...old, messages: [...old.messages, { ...local(id, message.text ?? "", null), ...shown }] }));
    setWriting(true);
    showNewest();
    deliver({ client_message_id: id, ...message }, null);
    return id;
  }

  function write(words) {
    setText("");
    add({ text: words, action: null });
  }

  function say(sound) {
    keepSound(add({ sound }, { voice: true }), sound);
  }

  /** What was tapped, in words for the chat, and as an action for the server. The part stays until it is saved. */
  function tap(words, action) {
    const id = crypto.randomUUID();
    deliver({ client_message_id: id, text: words, action }, local(id, words, action.type));
  }

  /** The buttons that confirm, move or cancel, and the one for the team. */
  async function run(call) {
    setBusy(true);
    setError(null);
    try {
      show(await call());
    } catch (problem) {
      let explained = false;
      if (problem.data?.state) {
        const { error: _, ...shown } = problem.data;
        show(shown);
        // The server may have written in the chat what happened. Then it isn't said twice.
        const { messages } = await customer.getChat(chat, lastId).catch(() => ({ messages: [] }));
        setScreen((old) => ({ ...old, messages: merge(old.messages, messages) }));
        explained = messages.some((message) => message.text === problem.message);
      }
      if (!explained) setError({ message: problem.message });
    }
    setBusy(false);
  }

  function retry() {
    const { retry: message } = error;
    setDown(withoutAi);
    if (message === "open") {
      setError(null);
      setAttempt(attempt + 1);
    } else if (message) deliver(message, message.action && local(message.client_message_id, message.text, message.action.type));
  }

  function startNew() {
    forgetSounds();
    forgetChat();
    setScreen(null);
    setText("");
    setError(null);
    setDown(withoutAi);
    setAttempt(attempt + 1);
  }

  const voice = microphone ? { onSend: say, words: CUSTOMER_WORDS } : null;

  const askTeam = () => run(() => customer.askForPerson(chat));

  if (!screen) {
    return (
      <Frame>
        <ChatHeader busy />
        <div className="flex-1 px-5 py-4 text-grey">{error ? <Problem error={error} onRetry={retry} /> : "Khul raha hai"}</div>
      </Frame>
    );
  }

  const { draft, change, days, request, catalogue, messages, products, services, suggestions } = screen;
  const problem = error && !(error.fields && partOf(screen) === "details" && Object.keys(error.fields).length) && (
    <Problem error={error} busy={busy} onRetry={down && error.retry !== "open" ? null : retry} />
  );
  const header = (
    <ChatHeader withPerson={withPerson} busy={busy} onNew={started ? startNew : undefined} onPerson={askTeam} />
  );

  if (!started && !down) {
    return (
      <Frame>
        {header}
        <Welcome services={catalogue.services} text={text} busy={busy} notice={problem} voice={voice} onText={setText} onAsk={write} />
      </Frame>
    );
  }

  const live = writing ? null : partOf(screen);
  const part = {
    times: () => (
      <Times
        key={`${change?.id} ${draft?.id} ${draft?.version} ${days[0].date} ${days[0].slots.length}`}
        days={days}
        booking={change ? null : draft.booking}
        area={draft?.customer.area}
        change={change}
        busy={busy}
        onKeep={(at) =>
          change
            ? run(() => customer.confirmChange(chat, change.id, at))
            : tap(`${day(at)}, ${time(at)}`, { type: "choose_slot", start_at: at })
        }
      />
    ),
    details: () => (
      <Details
        key={draft.id}
        draft={draft}
        areas={catalogue.areas}
        fields={error?.fields ?? {}}
        problem={error?.fields && error.message}
        busy={busy}
        onSave={(values) => tap(`${values.name}, ${place(values)}`, { type: "details", customer: values })}
      />
    ),
    products: () => (
      <Products
        key={messages.at(-1)?.id}
        products={products}
        busy={busy}
        onOrder={(chosen) =>
          tap(chosen.map(({ product, quantity }) => (quantity > 1 ? `${product.name} x ${quantity}` : product.name)).join(", "), {
            type: "choose_products",
            items: chosen.map(({ product, quantity }) => ({ product_id: product.id, quantity })),
          })
        }
      />
    ),
    services: () => <Services services={services} busy={busy} onPick={pickService} />,
    summary: () => (
      <Summary
        draft={draft}
        busy={busy}
        onChangeTime={() => tap("Waqt badlein", { type: "change_time" })}
        onQuantity={(item, quantity) =>
          tap(`${item.product_name} x ${quantity}`, { type: "set_quantity", product_id: item.product_id, quantity })
        }
        onConfirm={() => run(() => customer.confirmDraft(chat, draft.id, draft.version))}
      />
    ),
    change: () => (
      <Change
        change={change}
        busy={busy}
        onConfirm={() => run(() => customer.confirmChange(chat, change.id))}
        onKeep={() => tap(change.old_start_at ? "Booking rakhein" : "Order rakhein", { type: "keep" })}
      />
    ),
    booking: () => <Booking request={request} busy={busy || down} onAsk={write} />,
  }[live];

  function pickService(service) {
    tap(service.name, { type: "choose_service", service_id: service.id });
  }

  const saved = (draft ?? (withPerson ? null : request))?.customer;
  const items = threadOf(messages, {
    request: live === "booking" ? null : request,
    canEdit: Boolean(draft) && !withPerson,
    details: saved?.name && saved.address && saved.area ? `${saved.name}, ${place(saved)}` : null,
  });
  const chooseAgain = down && !live && !writing && screen.state !== "confirmed" && !withPerson;
  return (
    <Frame>
      {header}
      {/* Reversed, so the newest message stays in view without any script. */}
      <main ref={thread} className="no-bar flex min-h-0 flex-1 flex-col-reverse overflow-y-auto">
        <div className="mx-auto mb-auto flex w-full max-w-[720px] flex-col gap-5 px-5 pt-6 pb-7">
          <div role="log" aria-label="Messages" className="flex flex-col gap-5">
            {items.map((item) => (
              <Line key={item.key} item={item} request={request} busy={busy} down={down} onTap={tap} onAsk={write} load={() => customer.sound(chat, item.id)} />
            ))}
          </div>
          {chooseAgain && !busy && (
            <>
              <p className="text-pretty">
                {withoutAi && !error
                  ? "Kaam chunein, booking yahin ho jayegi."
                  : "Assistant abhi jawab nahi de raha. Kaam chunein, booking phir bhi ho jayegi."}
              </p>
              <Services
                services={catalogue.services}
                busy={busy}
                onPick={pickService}
                onParts={() => tap("Sirf part chahiye", { type: "show_products" })}
              />
            </>
          )}
          {part?.()}
          {withPerson && !busy && messages.at(-1)?.sender !== "person" && <WithTeam />}
          {busy && (
            <div className={writing ? undefined : "[animation:in_0.3s_0.6s_backwards]"}>
              <Work now>{doing || "Thora intezar karein"}</Work>
            </div>
          )}
          {!(chooseAgain && error?.retry) && problem}
        </div>
      </main>

      <footer className="px-5 pt-2 pb-[max(22px,env(safe-area-inset-bottom))]">
        <div className="mx-auto flex max-w-[680px] flex-col gap-3">
          {!down && !busy && suggestions.length > 0 && !withPerson && (
            <div className="no-bar -mx-5 flex gap-2 overflow-x-auto px-5 py-px sm:mx-0 sm:flex-wrap sm:px-0">
              {suggestions.map((words) => (
                <Pill key={words} onClick={() => write(words)}>
                  {words}
                </Pill>
              ))}
            </div>
          )}
          {down && !withPerson ? (
            <div className="flex flex-wrap gap-2">
              <Button className="min-h-[50px] flex-1" disabled={busy} onClick={error?.retry ? retry : () => setDown(false)}>
                {error?.retry ? "Dobara koshish karein" : "Likh kar batayein"}
              </Button>
              <CallTeam className="min-h-[50px] flex-1" />
            </div>
          ) : (
            <AskBox
              label="Message likhein"
              sendLabel="Bhejein"
              placeholder={withPerson ? "Message likhein" : "Kuch bhi poochein"}
              value={text}
              busy={busy}
              voice={voice}
              onChange={setText}
              onSend={write}
            />
          )}
        </div>
      </footer>
    </Frame>
  );
}

function Frame({ children }) {
  return <div className="flex h-dvh flex-col overflow-hidden bg-page">{children}</div>;
}

function Problem({ error, busy, onRetry }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3">
      <p className="text-danger">{error.message}</p>
      {error.retry && onRetry && !busy && <Button onClick={onRetry}>Dobara koshish karein</Button>}
    </div>
  );
}

/** load brings the sound of a voice message. */
function Line({ item: { id, kind, text, edit, voice }, request, busy, down, onTap, onAsk, load }) {
  if (voice) {
    return (
      <div className={`max-w-[82%] animate-in rounded-[20px] py-2.5 pr-4 pl-2.5 ${kind === "words" ? "self-end bg-bubble" : "self-start border border-field"}`}>
        <VoiceNote id={id} load={load} text={text} words={CUSTOMER_WORDS} />
      </div>
    );
  }
  if (kind === "words") {
    return <p className="max-w-[82%] animate-in self-end rounded-[20px] bg-bubble px-4 py-2.5 break-words whitespace-pre-wrap">{text}</p>;
  }
  if (kind === "work") return <Work>{text}</Work>;
  if (kind === "folded") return <Folded text={text} busy={busy} onEdit={edit && (() => onTap("Badlein", { type: edit }))} />;
  if (kind === "danger") return <DangerLine />;
  if (kind === "booking") return <Booking request={request} busy={busy || down} onAsk={onAsk} />;
  if (kind === "person") {
    return (
      <div className="max-w-[82%] animate-in self-start">
        <span className="block pb-1 pl-1 text-sm text-grey">Team</span>
        <p className="rounded-[20px] border border-field px-4 py-2.5 break-words whitespace-pre-wrap">{text}</p>
      </div>
    );
  }
  return <p className={`animate-in break-words whitespace-pre-line text-pretty ${kind === "note" ? "text-grey" : "-mt-2"}`}>{text}</p>;
}

function DangerLine() {
  return (
    <>
      <Danger />
      <p>Ab yahan team ka banda jawab dega. Aap mehfooz hain?</p>
    </>
  );
}
