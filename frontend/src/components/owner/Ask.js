"use client";

import { useState } from "react";
import ActionCard, { describe } from "@/components/owner/ActionCard";
import AnswerCard from "@/components/owner/AnswerCards";
import AskBox from "@/components/ui/AskBox";
import Button from "@/components/ui/Button";
import IconButton from "@/components/ui/IconButton";
import Pill from "@/components/ui/Pill";
import { owner } from "@/lib/api";
import { BUSINESS } from "@/lib/brand";

const SENT = 40; // the newest messages the AI gets
const FIRST = ["Who is free tomorrow?", "What needs packing?", "What is running low?", "How much did we sell this week?"];
const SHOWN = {
  team: "The team's day was shown as it was then, with buttons to assign the open visits. The owner may have used them.",
  orders: "The orders to pack were shown, each with its button. The owner may have used them.",
  stock: "These products were shown with their stock. The owner may have corrected it.",
  requests: "These requests were shown.",
  figures: "The figures were shown.",
};

/** The conversation for the server, with what was shown and what happened to every prepared action. */
function forServer(entries) {
  return entries
    .flatMap(({ sender, text, card, actions = [], results = {} }) => {
      const app = [card && SHOWN[card.type], ...actions.map((action, i) => describe(action, results[i]))].filter(Boolean);
      return [{ sender, text }, ...(app.length ? [{ sender: "app", text: app.join("\n").slice(0, 2000) }] : [])];
    })
    .slice(-SENT);
}

/**
 * The owner's AI, on Home: a box to ask in, and the newest answer under it with something to press.
 * It remembers the questions before, until the answer is closed or the page is left.
 */
export default function Ask() {
  const [entries, setEntries] = useState([]); // { sender, text, card, actions, results: { index: "done" or a problem } }
  const [suggestions, setSuggestions] = useState(FIRST);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [doing, setDoing] = useState(null); // what the AI is doing now
  const [error, setError] = useState(null);

  async function ask(all) {
    setEntries(all);
    setBusy(true);
    setError(null);
    try {
      const { suggestions: next, ...answer } = await owner.ask(forServer(all), setDoing);
      setEntries([...all, { sender: "ai", ...answer }]);
      setSuggestions(next.length ? next : FIRST);
    } catch (problem) {
      setError(problem.message);
    }
    setDoing(null);
    setBusy(false);
  }

  function send(words) {
    setText("");
    ask([...entries, { sender: "owner", text: words }]);
  }

  function close() {
    setEntries([]);
    setSuggestions(FIRST);
    setError(null);
  }

  function keepResult(index, result) {
    setEntries((old) => [...old.slice(0, -1), { ...old.at(-1), results: { ...old.at(-1).results, [index]: result } }]);
  }

  const asked = entries.findLast((entry) => entry.sender === "owner");
  const answer = entries.at(-1)?.sender === "ai" ? entries.at(-1) : null;
  return (
    <>
      <div className="pt-5 md:pt-[26px]">
        <AskBox
          label={`Ask or tell ${BUSINESS}`}
          sendLabel="Send"
          placeholder="Ask, or say what to change"
          value={text}
          busy={busy}
          onChange={setText}
          onSend={send}
        />
        <div role="group" aria-label="Things to ask" className="no-bar -mx-5 flex gap-2 overflow-x-auto px-5 pt-3 pb-px md:mx-0 md:flex-wrap md:px-0 md:pt-3.5">
          {suggestions.map((question) => (
            <Pill key={question} disabled={busy} onClick={() => send(question)}>
              {question}
            </Pill>
          ))}
        </div>
      </div>

      {asked && (
        <section aria-live="polite" aria-label="Answer" className="pt-7">
          <div className="flex items-center gap-2.5">
            <h2 className="min-w-0 flex-1 text-[17px] font-medium tracking-[-0.015em] break-words">{asked.text}</h2>
            <IconButton icon="close" label="Close answer" disabled={busy} onClick={close} className="-mr-2.5 text-grey" />
          </div>
          {busy && (
            <p role="status" className="flex animate-wait items-center gap-2.5 py-1 text-grey">
              <span aria-hidden="true" className="size-[7px] rounded-full bg-ink" />
              {doing || "Thinking"}
            </p>
          )}
          {error && !busy && (
            <div role="alert" className="flex flex-wrap items-center gap-3 py-1">
              <p className="text-danger">{error}</p>
              <Button onClick={() => ask(entries)}>Try again</Button>
            </div>
          )}
          {answer && !busy && (
            <div className="flex flex-col gap-3.5">
              <p className="animate-in break-words whitespace-pre-line text-pretty">{answer.text}</p>
              {answer.card && <AnswerCard key={entries.length} card={answer.card} />}
              {answer.actions.length > 0 && (
                <ul aria-label="Prepared for you" className="flex flex-col gap-3">
                  {answer.actions.map((action, index) => (
                    <ActionCard
                      key={`${entries.length} ${index}`}
                      action={action}
                      result={answer.results?.[index]}
                      onResult={(result) => keepResult(index, result)}
                    />
                  ))}
                </ul>
              )}
            </div>
          )}
        </section>
      )}
    </>
  );
}
