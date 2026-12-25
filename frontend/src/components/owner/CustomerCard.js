import Avatar from "@/components/owner/Avatar";
import { nameOf } from "@/components/owner/ChatList";
import Icon from "@/components/ui/Icon";
import { phone, when } from "@/lib/format";

/** Who is on the other side of a chat, and what they asked for before. */
export default function CustomerCard({ chat }) {
  const { customer, requests } = chat;
  const name = nameOf(chat);
  const address = [customer.address, customer.area].filter(Boolean).join(", ");
  return (
    <aside aria-label={`About ${name}`} className="min-w-0 flex-[1_1_230px] p-5">
      <div className="flex flex-col items-center gap-2 pb-4 text-center">
        <Avatar id={chat.id} name={name} className="size-16" />
        <strong className="max-w-full text-xl break-words">{name}</strong>
      </div>
      <ul className="flex flex-col gap-3 border-t border-line py-4">
        <Detail icon="phone">{customer.phone ? phone(customer.phone) : "No phone number yet"}</Detail>
        <Detail icon="pin">{address || "No address yet"}</Detail>
        {requests.map((request) => (
          <Detail key={request.id} icon={request.start_at ? "calendar" : "box"}>
            {request.summary}
            <span className="block text-[15px] text-grey">
              No. {request.reference}, {request.start_at ? when(request.start_at) : "delivery"}
              {request.status !== "confirmed" && `, ${request.status}`}
            </span>
          </Detail>
        ))}
      </ul>
      {customer.phone && (
        <a
          href={`tel:${customer.phone}`}
          className="flex min-h-12 items-center justify-center gap-2 rounded-xl bg-soft px-3 text-center font-semibold text-brand"
        >
          <Icon name="phone" size={20} />
          Call {name}
        </a>
      )}
    </aside>
  );
}

function Detail({ icon, children }) {
  return (
    <li className="flex gap-2.5">
      <span className="text-brand">
        <Icon name={icon} />
      </span>
      <span className="min-w-0 break-words">{children}</span>
    </li>
  );
}
