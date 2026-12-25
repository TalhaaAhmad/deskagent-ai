import { useState } from "react";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { nameOf } from "@/components/owner/ChatList";
import { daysAway, time, when } from "@/lib/format";

const REASONS = {
  danger: "Possible danger",
  customer_asked: "The customer asked for a person",
  unclear: "The AI didn't understand",
  unusual_request: "An unusual request",
};
const QUICK = ["Technician 30 minute mein aa raha hai", "Kya dhuan nazar aa raha hai?", "Main aap ko call kar raha hoon"];
const SENDERS = { ai: "AI", system: "AI", person: "You" };
const MAX_LENGTH = 1000;

function bar({ status, handover_reason: reason }) {
  if (status === "person") return ["bg-good text-good-ink", "You are replying", "AI is paused"];
  if (status === "waiting") {
    const colours = reason === "danger" ? "bg-danger text-white" : "bg-electrical text-electrical-ink";
    return [colours, REASONS[reason] ?? "Needs a person", "AI is paused"];
  }
  if (status === "finished") return ["bg-soft text-brand", "Booking made", "The AI answers if the customer writes again"];
  return ["bg-soft text-brand", "AI is replying", "You can take over at any time"];
}

/** One chat. onSend returns a promise that is true when the reply was sent. */
export default function ChatThread({ chat, busy, error, onTakeOver, onGiveBack, onSend }) {
  const [text, setText] = useState("");
  const [colours, title, note] = bar(chat);
  const mine = chat.status === "person";
  const name = nameOf(chat);

  async function submit(event) {
    event.preventDefault();
    const words = text.trim();
    if (words && !busy && (await onSend(words))) setText("");
  }

  return (
    <section aria-label={`Chat with ${name}`} className="flex min-w-0 flex-[999_1_460px] flex-col bg-thread">
      <div className={`flex flex-wrap items-center gap-3 px-[18px] py-3.5 ${colours}`}>
        <Icon name={chat.status === "waiting" ? "warning" : "chat"} />
        <div className="flex-[1_1_200px] leading-snug">
          <strong>{title}</strong>
          <p className="text-[15px]">{note}</p>
        </div>
        <button
          type="button"
          disabled={busy}
          onClick={mine ? onGiveBack : onTakeOver}
          className="min-h-[46px] rounded-xl bg-white px-[18px] font-semibold text-brand disabled:opacity-60"
        >
          {mine ? "Give back to AI" : "Take over"}
        </button>
      </div>

      {chat.handover_summary && (
        <p className="border-b border-line bg-white px-[18px] py-3 break-words">
          <strong>What the AI says: </strong>
          {chat.handover_summary}
        </p>
      )}

      {/* Reversed, so the newest message stays in view without any script. */}
      <div className="flex h-[min(520px,60dvh)] flex-col-reverse overflow-y-auto">
        <div role="log" aria-label="Messages" className="mb-auto flex flex-col gap-3 px-[18px] py-[22px]">
          {chat.messages.map((message, i) => (
            <Bubble key={message.id} message={message} last={chat.messages[i + 1]?.sender !== message.sender} />
          ))}
        </div>
      </div>

      <div className="border-t border-line bg-white px-[18px] py-3.5">
        {error && (
          <p role="alert" className="pb-3 text-danger">
            {error}
          </p>
        )}
        {mine ? (
          <>
            <div className="flex flex-wrap gap-2 pb-3">
              {QUICK.map((words) => (
                <button
                  key={words}
                  type="button"
                  onClick={() => setText(words)}
                  className="min-h-11 rounded-full bg-soft px-3.5 text-left font-medium text-brand"
                >
                  {words}
                </button>
              ))}
            </div>
            <form onSubmit={submit} className="flex gap-2.5">
              <input
                aria-label={`Reply to ${name}`}
                placeholder={`Reply to ${name}`}
                autoComplete="off"
                maxLength={MAX_LENGTH}
                value={text}
                onChange={(event) => setText(event.target.value)}
                className="h-[50px] min-w-0 flex-1 rounded-[14px] border-[1.5px] border-field bg-white px-4"
              />
              <Button look="fill" type="submit" disabled={busy || !text.trim()} className="min-h-[50px]">
                <Icon name="send" size={20} />
                Send
              </Button>
            </form>
          </>
        ) : (
          <p className="py-1 text-grey">
            {chat.status === "waiting"
              ? "Take over to reply. The AI stays silent until you do."
              : "Take over to reply. The AI is silent while you do."}
          </p>
        )}
      </div>
    </section>
  );
}

function Bubble({ message, last }) {
  const { sender, text, created_at: at } = message;
  const customer = sender === "customer";
  const look = customer
    ? "rounded-bl-[5px] bg-white"
    : sender === "person"
      ? "rounded-br-[5px] bg-brand text-white"
      : "rounded-br-[5px] bg-ai-bubble";
  return (
    <div className={`flex flex-col gap-1 ${customer ? "items-start" : "items-end"}`}>
      <p className={`max-w-[min(440px,88%)] rounded-[18px] px-4 py-3 break-words whitespace-pre-line ${look}`}>{text}</p>
      {last && (
        <p className="text-sm text-grey">
          {customer ? "" : `${SENDERS[sender]}, `}
          {daysAway(at) === 0 ? time(at) : when(at)}
        </p>
      )}
    </div>
  );
}
