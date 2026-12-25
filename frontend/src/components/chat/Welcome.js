import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import KindBadge from "@/components/ui/KindBadge";
import TechnicianPicture from "@/components/ui/TechnicianPicture";
import { rupees } from "@/lib/format";

const TILES = 6;

/** The first screen. onAsk gets the words to send. */
export default function Welcome({ services, busy, onAsk, onBooking, onChat }) {
  return (
    <div className="flex flex-col gap-3.5 p-4">
      <TechnicianPicture />
      <h1 className="pt-1 text-[25px] leading-tight font-extrabold tracking-tight">
        Assalam o alaikum! Aaj kya theek karna hai?
      </h1>
      <div className="grid grid-cols-2 gap-3">
        {services.slice(0, TILES).map((service) => (
          <button
            key={service.id}
            type="button"
            disabled={busy}
            onClick={() => onAsk(`${service.name} ke liye technician chahiye`)}
            className="flex flex-col items-start gap-3 rounded-[20px] bg-white p-3.5 text-left shadow-card disabled:opacity-60"
          >
            <KindBadge kind={service.skill} className="size-[46px]" />
            <span>
              <strong className="block leading-tight">{service.name}</strong>
              <span className="text-sm text-grey">{rupees(service.price)}</span>
            </span>
          </button>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Button disabled={busy} onClick={() => onAsk("Mujhe ek part order karna hai")}>
          <Icon name="remote" size={20} />
          Part order
        </Button>
        <Button disabled={busy} onClick={onBooking}>
          <Icon name="calendar" size={20} />
          Meri booking
        </Button>
      </div>
      {onChat && (
        <Button look="soft" onClick={onChat}>
          <Icon name="chat" size={20} />
          Chat jari rakhein
        </Button>
      )}
    </div>
  );
}
