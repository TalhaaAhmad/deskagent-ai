import Link from "next/link";
import { hoursAround, lines, standing } from "@/lib/day";
import { time } from "@/lib/format";

const ROW = 66;
const LOOKS = {
  done: "bg-bubble text-grey",
  now: "bg-ink text-white",
  next: "bg-white text-ink ring-1 ring-frame ring-inset",
  open: "border-[1.5px] border-dashed border-danger/60 bg-white text-danger",
};
const DOTS = { done: "border-idle bg-idle", now: "border-ink bg-ink", next: "border-ink bg-white", open: "border-danger bg-danger" };

const linkTo = (visit) => `/owner/requests?id=${visit.id}`;

/** One day: a row for each technician and one for visits nobody has. A list on a phone. now is in milliseconds. */
export default function DayTimeline({ day, now }) {
  return (
    <>
      <ol className="md:hidden">
        {day.visits.map((visit) => {
          const where = standing(visit, now);
          return (
            <li key={visit.id} className="border-t border-line">
              <Link href={linkTo(visit)} className={`flex items-start gap-3 py-3 leading-[1.4] ${where === "open" ? "text-danger" : where === "done" ? "text-faint" : ""}`}>
                <span className={`mt-[7px] size-2.5 flex-none rounded-full border-[1.5px] ${DOTS[where]}`} />
                <span className="w-[74px] flex-none tabular-nums">{time(visit.start_at)}</span>
                <span className="min-w-0 flex-1">
                  <span className={where === "now" ? "font-medium" : ""}>{visit.summary}</span>
                  <span className={`block text-[15px] ${where === "open" ? "" : "text-grey"}`}>
                    {visit.area}, {visit.technician?.name ?? "no technician"}
                  </span>
                </span>
              </Link>
            </li>
          );
        })}
      </ol>
      <Grid day={day} now={now} />
    </>
  );
}

function Grid({ day: { technicians, visits, opens_at: opens, closes_at: closes, is_today: isToday }, now }) {
  const span = hoursAround([opens, closes, ...visits.flatMap((visit) => [visit.start_at, visit.end_at])]);
  if (!span) return null;
  const { from, to, hours } = span;
  const place = (moment) => ((moment - from) / (to - from)) * 100;

  // Someone who left still has a row while they have a visit.
  const people = [...technicians];
  for (const { technician } of visits) {
    if (technician && !people.some((person) => person.id === technician.id)) people.push(technician);
  }
  const nobody = visits.filter((visit) => !visit.technician && visit.status !== "completed");
  return (
    <div className="relative hidden overflow-x-auto overflow-y-hidden md:block">
      <div className="relative min-w-[760px]">
        <div aria-hidden="true" className="relative ml-[92px] h-[30px] text-sm text-grey tabular-nums">
          {hours.map((hour) => (
            <span key={hour} style={{ left: `${place(hour)}%` }} className="absolute px-0.5 whitespace-nowrap">
              {time(hour).replace(":00", "")}
            </span>
          ))}
        </div>
        {people.map((person) => (
          <Row
            key={person.id}
            name={person.name}
            note={person.off ? "Off" : null}
            visits={visits.filter((visit) => visit.technician?.id === person.id)}
            place={place}
            now={now}
          />
        ))}
        {nobody.length > 0 && <Row name="Nobody yet" tone="text-danger" visits={nobody} place={place} now={now} />}
        {isToday && now > from && now < to && (
          <div aria-hidden="true" className="pointer-events-none absolute top-7 right-0 bottom-0 left-[92px]">
            <span style={{ left: `${place(now)}%` }} className="absolute inset-y-0 w-px bg-danger" />
          </div>
        )}
      </div>
    </div>
  );
}

function Row({ name, note, tone = "", visits, place, now }) {
  const found = lines(visits);
  return (
    <div className="flex border-t border-line" style={{ height: Math.max(1, found.length) * ROW }}>
      <span className={`flex w-[92px] flex-none flex-col justify-center leading-tight ${tone}`}>
        <span className="truncate pr-2">{name}</span>
        {note && <span className="text-sm text-grey">{note}</span>}
      </span>
      <div className="relative flex-1">
        {found.map((line, n) =>
          line.map((visit) => {
            const left = place(Date.parse(visit.start_at));
            const where = standing(visit, now);
            const about = `${visit.summary} for ${visit.customer_name}, ${time(visit.start_at)} to ${time(visit.end_at)}, ${visit.area}, ${where === "done" ? "finished" : (visit.technician?.name ?? "no technician")}`;
            return (
              <Link
                key={visit.id}
                href={linkTo(visit)}
                aria-label={about}
                title={about}
                style={{ left: `${left}%`, width: `${place(Date.parse(visit.end_at)) - left}%`, top: n * ROW, height: ROW }}
                className="absolute z-[1] px-0.5 py-1.5"
              >
                <span className={`block h-full overflow-hidden rounded-[10px] px-[11px] py-[9px] text-sm leading-[1.35] whitespace-nowrap ${LOOKS[where]}`}>
                  <strong className="block truncate">{visit.summary}</strong>
                  {visit.area}
                </span>
              </Link>
            );
          }),
        )}
      </div>
    </div>
  );
}
