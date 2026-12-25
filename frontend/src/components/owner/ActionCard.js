import { useState } from "react";
import Done from "@/components/owner/Done";
import Button from "@/components/ui/Button";
import Drawing from "@/components/ui/Drawing";
import Icon from "@/components/ui/Icon";
import Panel from "@/components/ui/Panel";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { day, time, when } from "@/lib/format";

// What each prepared action is called, what it says afterwards, and the dashboard call that does it.
const KINDS = {
  assign: {
    words: (action) => `Send ${action.technician.name}`,
    done: (action) => `${action.technician.name} is going`,
    call: (action) => owner.assign(action.request_id, action.technician.id, action.version),
  },
  move: {
    words: () => "Move the visit",
    done: (action) => `Moved to ${when(action.new_start_at)}`,
    call: (action) => owner.editRequest(action.request_id, { version: action.version, start_at: action.new_start_at }),
  },
  pack: { words: () => "Mark packed", done: () => "Packed", call: (action) => owner.pack(action.request_id, action.version) },
  complete: {
    words: () => "Mark finished",
    done: () => "Finished",
    call: (action) => owner.setStatus(action.request_id, "completed", action.version),
  },
  cancel: {
    words: () => "Cancel request",
    done: () => "Cancelled",
    call: (action) => owner.setStatus(action.request_id, "cancelled", action.version),
  },
  reply: {
    words: () => "Take over and send",
    done: () => "Sent. The AI stays silent in this chat",
    call: async (action) => {
      await owner.takeOver(action.conversation_id);
      await owner.reply(action.conversation_id, action.text);
    },
  },
};

/** In words, for the AI's next turn. result is undefined, "done" or what went wrong. */
export function describe(action, result) {
  const what = `${KINDS[action.type].words(action)}: ${action.title}`;
  if (!result) return `${what}. A button for this is shown. The owner hasn't pressed it.`;
  return result === "done" ? `${what}. The owner pressed the button, and it is done.` : `${what}. It failed: ${result}`;
}

/** One prepared action. Nothing happens before its button is pressed. onResult gets "done" or what went wrong. */
export default function ActionCard({ action, result, onResult }) {
  const [busy, setBusy] = useState(false);
  const { words, done, call } = KINDS[action.type];

  async function press() {
    setBusy(true);
    try {
      await call(action);
      onResult("done");
      window.dispatchEvent(new Event(OWNER_CHANGED));
    } catch (problem) {
      onResult(problem.message);
    }
    setBusy(false);
  }

  const end =
    result === "done" ? (
      <Done>{done(action)}</Done>
    ) : (
      <div className="flex flex-wrap items-center gap-2">
        <Button look={action.type === "cancel" ? "line" : "fill"} disabled={busy} onClick={press} className={action.type === "cancel" ? "text-danger" : ""}>
          {busy ? "One moment" : words(action)}
        </Button>
        {result && (
          <p role="alert" className="text-danger">
            {result}
          </p>
        )}
      </div>
    );

  return (
    <Panel as="li" className="animate-in p-[18px] sm:px-[22px] sm:py-5">
      <div className={`flex items-center gap-3.5 ${action.type === "move" || action.text ? "border-b border-line pb-[18px]" : "pb-4"}`}>
        {action.type === "reply" ? (
          <Icon name="chat" size={24} className="mx-2.5 text-grey" />
        ) : (
          <Drawing skill={action.skill} name={action.detail} size={48} />
        )}
        <div className="min-w-0 leading-[1.4]">
          <strong className="break-words">{action.type === "reply" ? `Reply to ${action.title}` : action.title}</strong>
          <p className="break-words text-grey">
            {action.type === "move"
              ? [action.detail, action.area].filter(Boolean).join(", ")
              : [action.detail, action.start_at && when(action.start_at)].filter(Boolean).join(", ")}
          </p>
        </div>
      </div>
      {action.type === "move" && <NewTime action={action} />}
      {action.text && <p className="my-[18px] ml-auto w-fit max-w-[90%] rounded-[20px] bg-ink px-4 py-2.5 break-words whitespace-pre-line text-white">{action.text}</p>}
      {end}
    </Panel>
  );
}

/** Now, then the new time, and who goes. */
function NewTime({ action: { start_at: from, new_start_at: to, technician, before } }) {
  const sameDay = day(from) === day(to);
  const words = (at) => (sameDay ? time(at) : `${day(at).split(" ").slice(0, 2).join(" ")}, ${time(at)}`);
  return (
    <dl className="flex flex-wrap items-center gap-x-3.5 gap-y-2 py-[18px]">
      <Moment name={sameDay ? `Now, ${day(from)}` : "Now"} words={words(from)} quiet />
      <Icon name="arrow" className="text-grey" />
      <Moment name="New time" words={words(to)} />
      <p className="flex-[1_1_100%] text-grey md:flex-[2_1_200px]">
        {technician
          ? `${technician.name} is free then, so it fits.`
          : before
            ? `${before.name} isn’t free then, so you choose somebody again.`
            : "Nobody is assigned yet."}
      </p>
    </dl>
  );
}

function Moment({ name, words, quiet }) {
  return (
    <div className="flex-1 leading-[1.35]">
      <dt className="text-sm text-grey">{name}</dt>
      <dd className={`text-[22px] font-medium tracking-[-0.025em] whitespace-nowrap tabular-nums ${quiet ? "text-faint" : ""}`}>{words}</dd>
    </div>
  );
}
