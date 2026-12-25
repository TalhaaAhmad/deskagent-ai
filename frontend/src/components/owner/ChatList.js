import { ago } from "@/lib/format";

/** Before the customer gives a name. */
export const nameOf = (chat) => chat.customer_name ?? "New customer";

function state({ status, waiting_since: since, last_message_at: last }) {
  if (status === "person") return "You";
  if (status === "finished") return "Booked";
  const time = ago(status === "waiting" ? since : last);
  return time === "now" ? "Now" : time;
}

/** Every chat, in the server's order. onOpen gets the id. */
export default function ChatList({ chats, openId, onOpen }) {
  const people = chats.filter((chat) => ["waiting", "person"].includes(chat.status));
  const others = chats.filter((chat) => !people.includes(chat));
  return (
    <>
      <Group title="Waiting for you" empty="Nobody is waiting." chats={people} openId={openId} onOpen={onOpen} />
      <Group title="The AI is handling" empty="No other chats yet." chats={others} openId={openId} onOpen={onOpen} />
    </>
  );
}

function Group({ title, empty, chats, openId, onOpen }) {
  return (
    <section className="pb-5">
      <h2 className="px-3.5 pb-1.5 text-sm text-grey">{title}</h2>
      {!chats.length && <p className="px-3.5 py-2">{empty}</p>}
      <ul>
        {chats.map((chat) => (
          <li key={chat.id}>
            <button
              type="button"
              aria-current={chat.id === openId ? "true" : undefined}
              onClick={() => onOpen(chat.id)}
              className={`block w-full rounded-xl px-3.5 py-[13px] text-left leading-[1.4] ${chat.id === openId ? "bg-bubble" : ""}`}
            >
              <span className="flex justify-between gap-2.5">
                <strong className="min-w-0 truncate">{nameOf(chat)}</strong>
                <span className={`flex-none text-sm ${chat.status === "waiting" ? "text-danger" : "text-grey"}`}>{state(chat)}</span>
              </span>
              <span className="block truncate text-grey">{chat.last_message}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
