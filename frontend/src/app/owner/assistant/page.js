"use client";

import { useRef, useState } from "react";
import ActionCard, { describe } from "@/components/owner/ActionCard";
import PageHeader from "@/components/owner/PageHeader";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { owner } from "@/lib/api";

const MAX_LENGTH = 1000;
const SENT = 40; // the newest messages the AI gets
const FIRST = [
  "Aaj mujhe kya karna hai?",
  "Kal kaun free hai?",
  "Assign a technician to every visit that has none",
  "How much did we sell this week?",
  "Which parts are running low?",
];

/** The conversation for the server, with what happened to every prepared action. */
function forServer(entries) {
  return entries
    .flatMap(({ sender, text, actions = [], results = {} }) => [
      { sender, text },
      ...(actions.length
        ? [{ sender: "app", text: actions.map((action, i) => describe(action, results[i])).join("\n").slice(0, 2000) }]
        : []),
    ])
    .slice(-SENT);
}

/** The owner's AI. The conversation lives only in this page, so it is gone after a refresh or signing out. */
export default function AssistantPage() {
  const [entries, setEntries] = useState([]); // { sender, text, actions, results: { index: "done" or a problem } }
  const [suggestions, setSuggestions] = useState(FIRST);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [doing, setDoing] = useState(null); // what the AI is doing now
  const [error, setError] = useState(null);
  const thread = useRef(null);
  const panel = useRef(null);

  function showNewest() {
    requestAnimationFrame(() => {
      thread.current?.scrollTo({ top: 0 }); // reversed, so its end is at 0
      panel.current?.scrollIntoView({ block: "end", behavior: "smooth" }); // on a phone it is below the menu
    });
  }

  async function ask(all) {
    setEntries(all);
    setBusy(true);
    setError(null);
    showNewest();
    try {
      const { suggestions: next, ...answer } = await owner.ask(forServer(all), setDoing);
      setEntries([...all, { sender: "ai", ...answer }]);
      setSuggestions(next);
      showNewest();
    } catch (problem) {
      setError(problem.message);
    }
    setDoing(null);
    setBusy(false);
  }

  function send(words) {
    setText("");
    setSuggestions([]);
    ask([...entries, { sender: "owner", text: words }]);
  }

  function keepResult(at, index, result) {
    setEntries((old) =>
      old.map((entry, i) => (i === at ? { ...entry, results: { ...entry.results, [index]: result } } : entry)),
    );
  }

  const words = text.trim();
  return (
    <div className="flex h-dvh flex-col px-4 pt-7 pb-5 sm:px-9">
      <PageHeader title="Assistant" note="Ask about your business. It prepares the work, and you press the button.">
        {entries.length > 0 && (
          <Button
            disabled={busy}
            onClick={() => {
              setEntries([]);
              setSuggestions(FIRST);
              setError(null);
            }}
          >
            New chat
          </Button>
        )}
      </PageHeader>

      <div ref={panel} className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-[18px] border border-line bg-thread">
        <div ref={thread} className="flex min-h-0 flex-1 flex-col-reverse overflow-y-auto">
          <div className="mb-auto flex w-full max-w-[820px] flex-col gap-4 px-[18px] py-[22px]">
            <div role="log" aria-label="Messages" className="flex flex-col gap-4">
              {entries.map((entry, at) => (
                <div key={at} className={`flex flex-col gap-3 ${entry.sender === "owner" ? "items-end" : ""}`}>
                  <p
                    className={`max-w-[92%] self-start rounded-[18px] px-4 py-3 break-words whitespace-pre-line ${
                      entry.sender === "owner" ? "self-end! rounded-br-[5px] bg-brand text-white" : "rounded-bl-[5px] bg-white"
                    }`}
                  >
                    {entry.text}
                  </p>
                  {entry.actions?.length > 0 && (
                    <ul aria-label="Prepared for you" className="flex flex-col gap-2.5">
                      {entry.actions.map((action, index) => (
                        <ActionCard
                          key={index}
                          action={action}
                          result={entry.results?.[index]}
                          onResult={(result) => keepResult(at, index, result)}
                        />
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
            {busy && (
              <p role="status" className="flex items-center gap-2.5 text-grey">
                <span aria-hidden="true" className="size-2.5 animate-pulse rounded-full bg-focus" />
                {doing ?? "Thinking"}
              </p>
            )}
            {error && !busy && (
              <div role="alert" className="flex flex-wrap items-center gap-3">
                <p className="text-danger">{error}</p>
                <Button onClick={() => ask(entries)}>Try again</Button>
              </div>
            )}
          </div>
        </div>

        <div className="border-t border-line bg-white px-[18px] py-3.5">
          {!busy && suggestions.length > 0 && (
            <div role="group" aria-label="Things to ask" className="flex flex-wrap gap-2 pb-3">
              {suggestions.map((question) => (
                <button
                  key={question}
                  type="button"
                  onClick={() => send(question)}
                  className="min-h-11 rounded-full bg-soft px-4 text-left font-medium text-brand"
                >
                  {question}
                </button>
              ))}
            </div>
          )}
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (words && !busy) send(words);
            }}
            className="flex gap-2.5"
          >
            <input
              aria-label="Ask the assistant"
              placeholder="Ask in English or Roman Urdu"
              autoComplete="off"
              maxLength={MAX_LENGTH}
              value={text}
              onChange={(event) => setText(event.target.value)}
              className="h-[50px] min-w-0 flex-1 rounded-[14px] border-[1.5px] border-field bg-white px-4"
            />
            <Button look="fill" type="submit" disabled={busy || !words} className="min-h-[50px]">
              <Icon name="send" size={20} />
              Ask
            </Button>
          </form>
        </div>
      </div>
    </div>
  );
}
