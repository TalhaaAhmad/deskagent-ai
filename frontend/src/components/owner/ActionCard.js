import { useState } from "react";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { owner, OWNER_CHANGED } from "@/lib/api";
import { when } from "@/lib/format";

// What each prepared action is called, its icon, and the dashboard call that does it.
const KINDS = {
  assign: {
    words: (action) => `Assign ${action.technician.name}`,
    icon: "person",
    call: (action) => owner.assign(action.request_id, action.technician.id, action.version),
  },
  pack: { words: () => "Mark packed", icon: "box", call: (action) => owner.pack(action.request_id, action.version) },
  complete: {
    words: () => "Mark completed",
    icon: "check",
    call: (action) => owner.setStatus(action.request_id, "completed", action.version),
  },
  cancel: {
    words: () => "Cancel request",
    icon: "close",
    call: (action) => owner.setStatus(action.request_id, "cancelled", action.version),
  },
  reply: {
    words: () => "Take over and send",
    icon: "send",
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
  const { words, icon, call } = KINDS[action.type];
  const done = result === "done";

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

  return (
    <li className="flex flex-wrap items-center gap-3.5 rounded-2xl border border-line bg-white p-4">
      <span className={`grid size-11 flex-none place-items-center rounded-[14px] ${done ? "bg-good text-good-ink" : "bg-soft text-brand"}`}>
        <Icon name={done ? "check" : icon} />
      </span>
      <div className="min-w-0 flex-[1_1_200px] leading-snug">
        <strong className="break-words">{action.title}</strong>
        <p className="text-[15px] break-words text-grey">
          {action.detail}
          {action.start_at && `, ${when(action.start_at)}`}
        </p>
        {action.text && <p className="mt-2 rounded-xl bg-page px-3.5 py-2.5 break-words whitespace-pre-line">{action.text}</p>}
        {result && !done && (
          <p role="alert" className="pt-1.5 text-danger">
            {result}
          </p>
        )}
      </div>
      {done ? (
        <span className="px-2 font-semibold text-good-ink">Done</span>
      ) : (
        <Button
          look={action.type === "cancel" ? "line" : "fill"}
          disabled={busy}
          onClick={press}
          className={action.type === "cancel" ? "text-danger" : ""}
        >
          {busy ? "One moment" : words(action)}
        </Button>
      )}
    </li>
  );
}
