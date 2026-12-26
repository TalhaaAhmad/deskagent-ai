"use client";

import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useRef, useState } from "react";
import AnswerCard from "@/components/owner/AnswerCards";
import PlanCard from "@/components/owner/PlanCard";
import AskBox from "@/components/ui/AskBox";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import Pill from "@/components/ui/Pill";
import VoiceNote from "@/components/ui/VoiceNote";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { BUSINESS } from "@/lib/brand";
import { forgetEntries, forServer, ideas, isYes, pageOf, savedEntries, saveEntries, waitingPlan } from "@/lib/assistant";
import { forgetSounds, hasSound, keepSound, stopSound, useMicrophone } from "@/lib/voice";
import { OWNER_WORDS } from "@/lib/voiceWords";

const LOOK_EVERY = 15000; // for what was prepared for waiting chats
const CHANGED = "Something changed meanwhile. Please check it again.";

/** Sent on window after a plan was carried out, so every page shows what is true now. */
const DID = "deskagent:assistant-did";

const Assistant = createContext(null);

/** { prepared, review(item) } for the pages: what is ready for a waiting chat, and a way to look at it in the assistant. */
export const useAssistant = () => useContext(Assistant);

/** The same button inside a page, where the one in the corner would cover something. That one goes away meanwhile. */
export function AssistantButton() {
  const { show, prepared, dock } = useAssistant();
  useEffect(() => {
    dock(true);
    return () => dock(false);
  }, [dock]);
  return (
    <Button title="Ask the assistant" aria-label="Ask the assistant" onClick={show} className="relative w-[46px] flex-none !px-0">
      <Icon name="assistant" />
      <Waiting count={prepared.length} />
    </Button>
  );
}

function Waiting({ count }) {
  if (!count) return null;
  return (
    <span className="absolute -top-2 -right-2 min-w-[22px] rounded-full border-2 border-white bg-danger px-1 text-center text-xs leading-[18px] font-medium text-white tabular-nums">
      {count}
      <span className="sr-only"> prepared for you</span>
    </span>
  );
}

/** Call reload after the AI changed something, on a page that doesn't look by itself. */
export function useAfterAssistant(reload) {
  const newest = useRef(reload);
  useEffect(() => {
    newest.current = reload;
  });
  useEffect(() => {
    const run = () => newest.current();
    window.addEventListener(DID, run);
    return () => window.removeEventListener(DID, run);
  }, []);
}

/** The owner's AI on every page of the dashboard: a button in the corner, and its chat. */
export default function AssistantProvider({ children }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [docked, dock] = useState(false); // the page has the button itself
  const [entries, setEntries] = useState([]); // { sender, text, card, plan, result: null, "done" or "no", voice: the id of its sound }
  const [suggestions, setSuggestions] = useState([]);
  const [recorded, setRecorded] = useState(null); // { id, sound }, until the server wrote down what was said
  const [busy, setBusy] = useState(null); // "asking" or "doing"
  const [doing, setDoing] = useState(null); // what the AI is doing now
  const [error, setError] = useState(null); // the AI didn't answer
  const [trouble, setTrouble] = useState(null); // { problem or notice } of the plan that waits
  const [prepared, setPrepared] = useState([]);
  // After the first drawing, because the server doesn't know the browser's storage.
  useEffect(() => {
    const kept = savedEntries();
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (kept.length) setEntries(kept);
  }, []);

  useEffect(() => {
    let current = true;
    const look = () => {
      if (document.hidden) return;
      owner
        .prepared()
        .then(({ items }) => current && setPrepared(items))
        .catch(() => {}); // the page itself shows the problem
    };
    look();
    const timer = setInterval(look, LOOK_EVERY);
    window.addEventListener(OWNER_CHANGED, look);
    return () => {
      current = false;
      clearInterval(timer);
      window.removeEventListener(OWNER_CHANGED, look);
    };
  }, []);

  function keep(all) {
    setEntries(all);
    saveEntries(all);
  }

  async function answer(all) {
    stopSound();
    keep(all);
    setBusy("asking");
    setError(null);
    setTrouble(null);
    setSuggestions([]);
    try {
      const page = pageOf(pathname, window.location.search);
      const { suggestions: next, ...said } = await owner.ask(forServer(all), page, setDoing);
      const voice = all.at(-1).voice && crypto.randomUUID(); // a voice message gets one back
      keep([...all, { sender: "ai", ...said, voice }]);
      setSuggestions(next);
    } catch (problem) {
      setError(problem.message);
    }
    setDoing(null);
    setBusy(null);
  }

  /** The owner's yes. all is the conversation, also with a yes that was typed. */
  async function approve(index, plan, all = entries) {
    keep(all);
    setBusy("doing");
    setTrouble(null);
    try {
      const { done, shown } = await owner.approve(plan);
      const now = { ...all[index], plan: { ...plan, shown }, result: done ? "done" : null };
      const typed = done && all.at(-1).sender === "owner" ? [{ sender: "ai", text: "Done." }] : [];
      keep([...all.map((entry, n) => (n === index ? now : entry)), ...typed]);
      if (done) {
        window.dispatchEvent(new Event(OWNER_CHANGED));
        window.dispatchEvent(new Event(DID));
      } else setTrouble({ notice: CHANGED });
    } catch (problem) {
      setTrouble({ problem: problem.message });
    }
    setBusy(null);
  }

  /** voice is the id of the recording in which the owner said this. */
  function ask(words, voice) {
    setOpen(true);
    if (busy) return;
    setRecorded(null);
    const all = [...entries, { sender: "owner", text: words, voice }];
    const waiting = waitingPlan(entries);
    if (waiting >= 0 && isYes(words)) approve(waiting, entries[waiting].plan, all);
    else answer(all);
  }

  /** A voice message. The assistant needs its words, so the server writes them down first. */
  async function say(message) {
    stopSound();
    keepSound(message.id, message.sound);
    setRecorded(message);
    setBusy("asking");
    setError(null);
    setSuggestions([]);
    try {
      const words = await owner.hear(message.sound);
      setBusy(null);
      ask(words, message.id);
    } catch (problem) {
      if (problem.code === "invalid_input") setRecorded(null); // nothing was said, so sending it again won't help
      setError(problem.message);
      setBusy(null);
    }
  }

  function refuse(index) {
    const { chat } = entries[index];
    keep(entries.map((entry, n) => (n === index ? { ...entry, result: "no" } : entry)));
    setTrouble(null);
    if (chat) owner.dropPrepared(chat).then(() => window.dispatchEvent(new Event(OWNER_CHANGED)), () => {});
  }

  /** What was prepared for a waiting chat joins the conversation, so the owner can also talk about it. */
  function review({ conversation_id: chat, text, steps, shown }) {
    setOpen(true);
    const same = entries.findIndex((entry) => entry.chat === chat && JSON.stringify(entry.plan.steps) === JSON.stringify(steps));
    if (busy || (same >= 0 && same === waitingPlan(entries))) return;
    setTrouble(null);
    setSuggestions([]);
    keep([...entries, { sender: "ai", text, plan: { steps, shown }, chat }]);
  }

  function startNew() {
    forgetSounds();
    setRecorded(null);
    forgetEntries();
    setEntries([]);
    setSuggestions([]);
    setError(null);
    setTrouble(null);
  }

  return (
    <Assistant.Provider value={{ prepared, review, dock, show: () => setOpen(true) }}>
      {children}
      {open ? (
        <Window
          {...{ entries, recorded, suggestions, busy, doing, error, trouble, prepared }}
          page={pageOf(pathname, typeof window === "undefined" ? "" : window.location.search)}
          onAsk={ask}
          onSay={(sound) => say({ id: crypto.randomUUID(), sound })}
          onRetry={recorded ? () => say(recorded) : entries.at(-1)?.sender === "owner" ? () => answer(entries) : null}
          onYes={approve}
          onNo={refuse}
          onReview={review}
          onNew={startNew}
          onClose={() => setOpen(false)}
        />
      ) : (
        !docked && <Opener waiting={prepared.length} onOpen={() => setOpen(true)} />
      )}
    </Assistant.Provider>
  );
}

/** In the corner of every page. On a phone it stands above the menu. */
function Opener({ waiting, onOpen }) {
  return (
    <button
      type="button"
      title="Ask the assistant"
      onClick={onOpen}
      className="fixed right-4 bottom-[calc(5.75rem+env(safe-area-inset-bottom))] z-20 grid size-14 place-items-center rounded-full bg-ink text-white shadow-window md:right-6 md:bottom-6"
    >
      <Icon name="assistant" size={26} />
      <span className="sr-only">Ask the assistant</span>
      <Waiting count={waiting} />
    </button>
  );
}

/** The chat itself: the whole screen on a phone, and a window in the corner on anything bigger. */
function Window({ entries, recorded, suggestions, busy, doing, error, trouble, prepared, page, onAsk, onSay, onRetry, onYes, onNo, onReview, onNew, onClose }) {
  const [text, setText] = useState("");
  const thread = useRef(null);
  const microphone = useMicrophone();
  const waiting = waitingPlan(entries);

  useEffect(() => {
    const close = (event) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);

  // The thread is reversed, so its end is at 0.
  useEffect(() => {
    thread.current?.scrollTo({ top: 0 });
  }, [entries.length, recorded, busy]);

  function send(words) {
    setText("");
    onAsk(words);
  }

  useEffect(() => stopSound, []);

  const ready = prepared.filter((item) => !entries.some((entry) => entry.chat === item.conversation_id && !entry.result));
  return (
    <section
      role="dialog"
      aria-label="Assistant"
      className="fixed inset-0 z-30 flex flex-col bg-white sm:inset-auto sm:right-5 sm:bottom-5 sm:h-[min(760px,calc(100dvh-40px))] sm:w-[440px] sm:rounded-[22px] sm:shadow-window"
    >
      <header className="flex items-center gap-1 border-b border-line py-2.5 pr-2 pl-4">
        <Icon name="assistant" size={22} />
        <h2 className="flex-1 pl-2 text-[17px] font-medium tracking-[-0.015em]">Assistant</h2>
        {entries.length > 0 && <IconButton icon="write" label="New conversation" disabled={Boolean(busy)} onClick={onNew} />}
        <IconButton icon="close" label="Close the assistant" onClick={onClose} />
      </header>

      <div ref={thread} className="@container flex min-h-0 flex-1 flex-col-reverse overflow-y-auto [scrollbar-width:thin]">
        <div role="log" aria-label="Conversation" className="mb-auto flex flex-col gap-4 px-4 py-5">
          {!entries.length && !recorded && <Start page={page} busy={busy} onAsk={send} />}
          {entries.map((entry, index) =>
            entry.sender === "owner" && hasSound(entry.voice) ? (
              <Spoken key={index} id={entry.voice} text={entry.text} mine />
            ) : entry.sender === "owner" ? (
              <p key={index} className="max-w-[85%] self-end rounded-[20px] bg-bubble px-4 py-2.5 break-words whitespace-pre-line">
                {entry.text}
              </p>
            ) : (
              <div key={index} className="flex flex-col gap-3">
                {entry.voice ? (
                  <Spoken id={entry.voice} text={entry.text} load={() => owner.readAloud(entry.text.slice(0, 2000))} />
                ) : (
                  <p className="break-words whitespace-pre-line text-pretty">{entry.text}</p>
                )}
                {entry.card && <AnswerCard card={entry.card} />}
                {entry.plan && (
                  <PlanCard
                    key={`${entry.plan.steps.length} ${index === waiting && Boolean(trouble?.notice)}`}
                    plan={entry.plan}
                    result={entry.result ?? (index === waiting ? null : "old")}
                    busy={Boolean(busy)}
                    problem={index === waiting ? trouble?.problem : null}
                    notice={index === waiting ? trouble?.notice : null}
                    onYes={(plan) => onYes(index, plan)}
                    onNo={() => onNo(index)}
                  />
                )}
              </div>
            ),
          )}
          {recorded && <Spoken id={recorded.id} text="" mine />}
          {busy === "asking" && (
            <p role="status" className="flex animate-wait items-center gap-2.5 text-grey">
              <span aria-hidden="true" className="size-[7px] rounded-full bg-ink" />
              {doing || (recorded ? "Listening" : "Thinking")}
            </p>
          )}
          {error && !busy && (
            <div role="alert" className="flex flex-wrap items-center gap-3">
              <p className="text-danger">{error}</p>
              {onRetry && <Button onClick={onRetry}>Try again</Button>}
            </div>
          )}
        </div>
      </div>

      <footer className="flex flex-col gap-2.5 border-t border-line px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))]">
        {ready.length > 0 && waiting < 0 && !busy && (
          <ul aria-label="Prepared for you">
            {ready.map((item) => (
              <li key={item.conversation_id} className="flex items-center gap-3 border-b border-line py-2 first:pt-0 last:border-b-0">
                <span className="min-w-0 flex-1 leading-[1.4]">
                  <strong>{item.customer_name ?? "New customer"}</strong>
                  <span className="line-clamp-2 text-grey">{item.text}</span>
                </span>
                <Button onClick={() => onReview(item)}>Review</Button>
              </li>
            ))}
          </ul>
        )}
        {suggestions.length > 0 && waiting < 0 && !busy && (
          <div role="group" aria-label="Things to ask next" className="no-bar -mx-4 flex gap-2 overflow-x-auto px-4 py-px">
            {suggestions.map((words) => (
              <Pill key={words} onClick={() => send(words)}>
                {words}
              </Pill>
            ))}
          </div>
        )}
        <AskBox
          label={`Ask or tell ${BUSINESS}`}
          sendLabel="Send"
          placeholder={waiting >= 0 ? "Say yes, or what to change" : "Ask, or say what to do"}
          value={text}
          busy={Boolean(busy)}
          autoFocus
          voice={microphone ? { onSend: onSay, words: OWNER_WORDS } : null}
          onChange={setText}
          onSend={send}
        />
      </footer>
    </section>
  );
}

/** A voice message. Its words are always there too, because the owner decides on names and prices. */
function Spoken({ id, text, load, mine }) {
  return (
    <div className={`max-w-[85%] rounded-[20px] py-2.5 pr-4 pl-2.5 ${mine ? "self-end bg-bubble" : "self-start ring-1 ring-frame ring-inset"}`}>
      <VoiceNote id={id} load={load} text={text} words={OWNER_WORDS} withText />
    </div>
  );
}

/** Before the first question: what it can do, starting with what the owner has open. */
function Start({ page, busy, onAsk }) {
  const { here, ask, act } = ideas(page);
  const groups = [
    [page.name === "chats" ? "This customer" : "This request", here],
    ["Ask", ask],
    ["Get it done", act],
  ];
  return (
    <>
      <p className="text-pretty">
        Ask about the business, or tell me what to do. I can change the team, hours, prices, stock and bookings, and write to customers. I always show you the steps
        first and wait for your yes.
      </p>
      {groups.map(
        ([name, items]) =>
          items.length > 0 && (
            <section key={name}>
              <h3 className="pb-2 text-sm text-grey">{name}</h3>
              <div className="flex flex-wrap gap-2">
                {items.map((words) => (
                  <Pill key={words} disabled={Boolean(busy)} onClick={() => onAsk(words)} className="!whitespace-normal text-left">
                    {words}
                  </Pill>
                ))}
              </div>
            </section>
          ),
      )}
    </>
  );
}
