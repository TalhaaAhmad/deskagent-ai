import Avatar from "@/components/owner/Avatar";
import { ago } from "@/lib/format";

/** Before the customer gives a name. */
export const nameOf = (chat) => chat.customer_name ?? "New customer";

function where({ status, handover_reason: reason, waiting_since: since, last_message_at: last }) {
  if (status === "waiting") return `${reason === "danger" ? "Danger," : "Waiting"} ${ago(since)}`;
  if (status === "person") return "You are replying";
  if (status === "finished") return "Finished";
  const time = ago(last);
  return time === "now" ? "Replying now" : `${time} ago`;
}

/** Every chat, in the server's order. onOpen gets the id. */
export default function ChatList({ chats, openId, onOpen }) {
  const people = chats.filter((chat) => ["waiting", "person"].includes(chat.status));
  const others = chats.filter((chat) => !people.includes(chat));
  return (
    <>
      <Group title="Need a person" empty="Nobody is waiting." chats={people} openId={openId} onOpen={onOpen} />
      <Group title="AI is handling" empty="No other chats yet." chats={others} openId={openId} onOpen={onOpen} />
    </>
  );
}

function Group({ title, empty, chats, openId, onOpen }) {
  return (
    <section className="pb-2.5">
      <h2 className="px-3 pt-1 pb-2 text-[17px] font-bold">{title}</h2>
      {!chats.length && <p className="px-3 pb-2 text-[15px] text-grey">{empty}</p>}
      <ul>
        {chats.map((chat) => (
          <li key={chat.id}>
            <button
              type="button"
              aria-current={chat.id === openId ? "true" : undefined}
              onClick={() => onOpen(chat.id)}
              className={`flex w-full items-center gap-3 rounded-[14px] p-3 text-left leading-snug ${
                chat.id === openId ? "bg-soft" : ""
              }`}
            >
              <Avatar id={chat.id} name={nameOf(chat)} />
              <span className="min-w-0">
                <strong className="block truncate">{nameOf(chat)}</strong>
                <span className="block truncate text-[15px]">{chat.last_message}</span>
                <span
                  className={`text-sm ${chat.status === "waiting" ? "font-semibold text-danger" : "text-grey"}`}
                >
                  {where(chat)}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
