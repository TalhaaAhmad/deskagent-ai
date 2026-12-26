import Link from "next/link";
import { useState } from "react";
import { AssistantButton, useAssistant } from "@/components/owner/Assistant";
import { nameOf } from "@/components/owner/ChatList";
import AskBox from "@/components/ui/AskBox";
import Button, { ButtonLink } from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import Icon from "@/components/ui/Icon";
import IconButton from "@/components/ui/IconButton";
import Pill from "@/components/ui/Pill";
import VoiceNote from "@/components/ui/VoiceNote";
import { owner } from "@/lib/api";
import { daysAway, phone, time, when } from "@/lib/format";
import { ownerThread } from "@/lib/ownerThread";
import { OWNER_WORDS } from "@/lib/voiceWords";

const REASONS = {
  danger: "It may be dangerous",
  customer_asked: "The customer asked for a person",
  unclear: "It didn’t understand",
  unusual_request: "An unusual request",
};
const READY = {
  danger: ["Kya sab mehfooz hain?", "Technician aaj hi bhej rahe hain", "Hum abhi call karte hain"],
  other: ["Ek minute, dekh kar batate hain", "Hum abhi call karte hain"],
};

const moment = (at) => (daysAway(at) === 0 ? time(at) : when(at));

/** One chat. Sending takes it over from the AI. onSend returns a promise that is true when the reply was sent. */
export default function ChatThread({ chat, busy, error, onBack, onTakeOver, onGiveBack, onSend }) {
  const { prepared, review } = useAssistant();
  const plan = prepared.find((item) => item.conversation_id === chat.id);
  const [text, setText] = useState("");
  const { customer, handover_reason: reason, status } = chat;
  const mine = status === "person";
  const inAddress = customer.address?.includes(customer.area); // many people write the area in their address
  const name = nameOf(chat);
  const ready = mine || status === "waiting" ? READY[reason === "danger" ? "danger" : "other"] : [];

  async function send(words) {
    if (await onSend(words)) setText("");
  }

  return (
    <section aria-label={`Chat with ${name}`} className="flex h-full min-w-0 flex-1 flex-col">
      <header className="flex items-center gap-2 border-b border-line py-3 pr-5 pl-2 md:py-[18px] lg:gap-2.5 lg:px-7">
        <IconButton icon="back" label="All chats" onClick={onBack} className="text-ink lg:hidden" />
        <div className="min-w-0 flex-1 leading-[1.35]">
          <h2 className="truncate text-lg font-medium tracking-[-0.02em]">{name}</h2>
          <p className="truncate text-grey">
            {customer.address && <span className="hidden sm:inline">{customer.address}, </span>}
            {customer.area && <span className={inAddress ? "sm:hidden" : undefined}>{customer.area}, </span>}
            {customer.phone ? phone(customer.phone) : customer.area || customer.address ? "no phone number yet" : "No phone number yet"}
          </p>
        </div>
        <AssistantButton />
        {customer.phone && (
          <ButtonLink href={`tel:${customer.phone}`} aria-label={`Call ${name}`} title={`Call ${name}`} className="w-[46px] flex-none !px-0">
            <Icon name="phone" size={18} />
          </ButtonLink>
        )}
        <Button look={mine ? "line" : "fill"} disabled={busy} onClick={mine ? onGiveBack : onTakeOver} className="flex-none">
          {mine ? "Give back to AI" : "Take over"}
        </Button>
      </header>

      {/* Reversed, so the newest message stays in view without any script. */}
      <div className="flex min-h-0 flex-1 flex-col-reverse overflow-y-auto [scrollbar-width:thin]">
        <div role="log" aria-label="Messages" className="mb-auto flex flex-col gap-3 px-5 py-6 lg:px-7">
          {ownerThread(chat).map(({ key, kind, message, request }) => {
            if (kind === "request") return <Request key={key} request={request} />;
            if (kind === "message") return <Words key={key} message={message} load={() => owner.sound(chat.id, message.id)} />;
            return (
              <div key={key} className={`self-center py-1 text-center text-sm text-balance ${reason === "danger" ? "text-danger" : "text-grey"}`}>
                <p>The AI stopped at {moment(chat.waiting_since)} and called you</p>
                {/* The words that sounded dangerous are right above. */}
                <p>{(reason !== "danger" && chat.handover_summary) || REASONS[reason]}</p>
              </div>
            );
          })}
          {mine && <p className="self-center py-1 text-center text-sm text-grey">You are replying now. The AI stays silent.</p>}
        </div>
      </div>

      <div className="px-5 pb-4 lg:px-7 lg:pb-6">
        {error && (
          <p role="alert" className="pb-3 text-danger">
            {error}
          </p>
        )}
        {plan && (
          <div className="mb-3 flex items-center gap-3 rounded-2xl bg-soft py-2.5 pr-2.5 pl-4 leading-[1.4]">
            <Icon name="assistant" className="text-grey" />
            <p className="line-clamp-3 min-w-0 flex-1">{plan.text}</p>
            <Button onClick={() => review(plan)}>Review</Button>
          </div>
        )}
        {ready.length > 0 && (
          <div role="group" aria-label="Ready replies" className="no-bar -mx-5 flex gap-2 overflow-x-auto px-5 pt-px pb-3 lg:mx-0 lg:flex-wrap lg:px-0">
            {ready.map((words) => (
              <Pill key={words} onClick={() => setText(words)}>
                {words}
              </Pill>
            ))}
          </div>
        )}
        <AskBox
          label={`Reply to ${name}`}
          sendLabel="Send"
          placeholder={mine ? `Reply to ${name}` : "Write here to take over"}
          value={text}
          busy={busy}
          onChange={setText}
          onSend={send}
        />
      </div>
    </section>
  );
}

const LOOKS = {
  customer: ["self-start bg-bubble", null],
  ai: ["self-end ring-1 ring-frame ring-inset", "The AI: "],
  person: ["self-end bg-ink text-white", "You: "],
};

/** load brings the sound of a voice message. Its words are always shown, because the team reads faster than it listens. */
function Words({ message: { id, sender, text, created_at: at, voice }, load }) {
  if (sender === "system") return <p className="self-center py-1 text-center text-sm text-balance text-grey">{text}</p>;
  const [look, who] = LOOKS[sender];
  if (voice) {
    return (
      <div title={moment(at)} className={`max-w-[85%] rounded-[20px] py-2.5 pr-4 pl-2.5 md:max-w-[78%] ${look}`}>
        {who && <span className="sr-only">{who}</span>}
        <VoiceNote id={id} load={load} text={text} words={OWNER_WORDS} withText />
      </div>
    );
  }
  return (
    <p title={moment(at)} className={`max-w-[85%] rounded-[20px] px-4 py-2.5 break-words whitespace-pre-line md:max-w-[78%] ${look}`}>
      {who && <span className="sr-only">{who}</span>}
      {text}
    </p>
  );
}

const ENDED = { completed: "finished", cancelled: "cancelled" };

/** What came out of the chat. It opens the request. */
function Request({ request }) {
  const { id, reference, skill, start_at: at, status, summary } = request;
  return (
    <Link href={`/owner/requests?id=${id}`} className="flex w-[min(340px,90%)] items-center gap-3.5 self-end rounded-2xl bg-white px-[18px] py-3.5 leading-[1.4] shadow-card">
      <Drawing skill={skill} name={summary} size={40} />
      <span className="min-w-0 flex-1">
        <strong className="block break-words">{summary}</strong>
        <span className="text-grey">{[reference, at ? when(at) : "delivery", ENDED[status]].filter(Boolean).join(", ")}</span>
      </span>
    </Link>
  );
}
