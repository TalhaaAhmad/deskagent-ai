import Part from "@/components/chat/Part";
import Drawing from "@/components/ui/Drawing";
import { rupees } from "@/lib/format";

/** Services to choose one from. onParts also offers products, for a customer who books without the AI. */
export default function Services({ services, busy, onPick, onParts }) {
  const row = "flex w-full items-center gap-3.5 border-b border-line py-3 text-left disabled:opacity-60";
  return (
    <Part label="Kaam chunein" className="px-[18px] py-1 *:last:border-b-0 sm:px-[22px]">
      {services.map((service) => (
        <button key={service.id} type="button" disabled={busy} onClick={() => onPick(service)} className={row}>
          <Drawing skill={service.skill} name={service.name} size={44} />
          <span className="min-w-0 flex-1">{service.name}</span>
          <span className="text-grey tabular-nums">{rupees(service.price)}</span>
        </button>
      ))}
      {onParts && (
        <button type="button" disabled={busy} onClick={onParts} className={row}>
          <Drawing name="Remote" size={44} />
          <span className="flex-1">Sirf part chahiye</span>
        </button>
      )}
    </Part>
  );
}
