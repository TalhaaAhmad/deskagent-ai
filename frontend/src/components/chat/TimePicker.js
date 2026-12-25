import Card from "@/components/chat/Card";
import { day, daysAway, noon, time } from "@/lib/format";

function note({ date, slots }) {
  if (!slots.length) return "Band";
  return ["Aaj", "Kal"][daysAway(noon(date))] ?? `${slots.length} waqt`;
}

const look = (on) => (on ? "border-brand bg-brand text-white" : "border-field bg-white");

/** Days and free times from the server. date and startAt are what is chosen now. */
export default function TimePicker({ days, date, startAt, busy, onDate, onTime }) {
  const slots = days.find((option) => option.date === date)?.slots ?? [];
  const minutes = slots.length ? (new Date(slots[0].end_at) - new Date(slots[0].start_at)) / 60000 : 0;
  return (
    <Card label="Waqt chunein">
      <h2 className="pb-3 text-lg font-bold">Din</h2>
      <div className="grid grid-cols-4 gap-2">
        {days.map((option) => {
          const [name, number] = day(noon(option.date)).split(" ");
          const shut = !option.slots.length;
          return (
            <button
              key={option.date}
              type="button"
              disabled={busy || shut}
              aria-pressed={option.date === date}
              onClick={() => onDate(option.date)}
              className={`flex flex-col items-center rounded-[14px] border-[1.5px] py-[9px] leading-tight ${
                shut ? "border-off bg-off text-grey" : look(option.date === date)
              }`}
            >
              <span className="text-sm">{name}</span>
              <strong className="text-[21px]">{number}</strong>
              <span className="text-[13px]">{note(option)}</span>
            </button>
          );
        })}
      </div>
      <h2 className="pt-5 pb-3 text-lg font-bold">Waqt</h2>
      <div className="grid grid-cols-2 gap-2.5">
        {slots.map((slot) => (
          <button
            key={slot.start_at}
            type="button"
            disabled={busy}
            aria-pressed={slot.start_at === startAt}
            onClick={() => onTime(slot.start_at)}
            className={`min-h-[52px] rounded-[14px] border-[1.5px] text-[17px] font-semibold ${look(slot.start_at === startAt)}`}
          >
            {time(slot.start_at)}
          </button>
        ))}
      </div>
      {minutes > 0 && (
        <p className="pt-3.5 text-[15px] text-grey">Kaam mein taqreeban {minutes / 60} ghante lagte hain.</p>
      )}
    </Card>
  );
}
