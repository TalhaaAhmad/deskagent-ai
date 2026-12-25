import Link from "next/link";
import Avatar from "@/components/owner/Avatar";
import Icon from "@/components/ui/Icon";
import { KINDS } from "@/components/ui/KindBadge";
import { time } from "@/lib/format";

const HOUR = 60 * 60 * 1000;
const VISIT_HEIGHT = 82;

const words = (skills) =>
  skills.map((skill) => (skill === "ac" ? "AC" : skill)).join(", ").replace(/^./, (first) => first.toUpperCase());

/** Puts visits that overlap below each other. Returns a list of lines. */
function lines(visits) {
  const found = [];
  for (const visit of visits) {
    const line = found.find((other) => new Date(other.at(-1).end_at) <= new Date(visit.start_at));
    if (line) line.push(visit);
    else found.push([visit]);
  }
  return found;
}

/** One day: a row for each technician, and one for visits nobody has. now is a moment in milliseconds. */
export default function DayTimeline({ day, now }) {
  const { technicians, visits, opens_at: opens, closes_at: closes, is_today: isToday } = day;
  const moments = [opens, closes, ...visits.flatMap((visit) => [visit.start_at, visit.end_at])].filter(Boolean).map(Date.parse);
  if (!moments.length) return null;
  const from = Math.floor(Math.min(...moments) / HOUR) * HOUR;
  const to = Math.ceil(Math.max(...moments) / HOUR) * HOUR;
  const place = (moment) => `${((moment - from) / (to - from)) * 100}%`;
  const hours = Array.from({ length: (to - from) / HOUR }, (_, n) => from + n * HOUR);

  // Someone who left still has a row while they have a visit.
  const people = [...technicians];
  for (const { technician } of visits) {
    if (technician && !people.some((person) => person.id === technician.id)) people.push({ ...technician, skills: [] });
  }
  const unassigned = visits.filter((visit) => !visit.technician);

  return (
    <section aria-label="Visits" className="overflow-x-auto overflow-y-hidden rounded-[18px] border border-line bg-white">
      <div className="relative min-w-[1040px]">
        <div aria-hidden="true" className="absolute inset-y-0 right-0 left-[168px]">
          {hours.map((hour) => (
            <div
              key={hour}
              style={{ left: place(hour) }}
              className="absolute inset-y-0 border-l border-grid px-2 py-3 text-sm whitespace-nowrap text-grey"
            >
              {time(hour).replace(":00", "")}
            </div>
          ))}
        </div>
        <div className="h-11" />
        {people.map((person) => (
          <Row key={person.id} visits={visits.filter((visit) => visit.technician?.id === person.id)} place={place}>
            <Avatar id={person.id} name={person.name} className="size-10" />
            <span className="min-w-0 leading-tight">
              <strong>{person.name}</strong>
              <span className="block text-sm text-grey">{person.off ? "Day off" : words(person.skills)}</span>
            </span>
          </Row>
        ))}
        <Row visits={unassigned} place={place}>
          {unassigned.length ? (
            <strong className="text-danger">No technician</strong>
          ) : (
            <span className="font-semibold whitespace-nowrap text-good-ink">
              {visits.length ? "Every visit has a technician" : "No visits"}
            </span>
          )}
        </Row>
        {isToday && now > from && now < to && (
          <div aria-hidden="true" className="pointer-events-none absolute top-11 right-0 bottom-0 left-[168px]">
            <div style={{ left: place(now) }} className="absolute inset-y-0 w-0.5 bg-danger" />
          </div>
        )}
      </div>
    </section>
  );
}

function Row({ visits, place, children }) {
  const found = lines(visits);
  return (
    <div className="relative flex border-t border-grid" style={{ height: Math.max(1, found.length) * VISIT_HEIGHT }}>
      <div className="flex w-[168px] flex-none items-center gap-2.5 pl-4">{children}</div>
      <div className="relative flex-1">
        {found.map((line, n) =>
          line.map((visit) => <Visit key={visit.id} visit={visit} top={n * VISIT_HEIGHT} place={place} />),
        )}
      </div>
    </div>
  );
}

function Visit({ visit, top, place }) {
  const { start_at: start, end_at: end, skill, summary, area, technician, status, customer_name: customer } = visit;
  const [icon, colours] = KINDS[skill] ?? ["home", "bg-soft text-brand"];
  const done = status === "completed";
  const left = place(Date.parse(start));
  return (
    <Link
      href={`/owner/requests?id=${visit.id}`}
      aria-label={`${summary} for ${customer}, ${time(start)} to ${time(end)}, ${area}, ${done ? "completed" : (technician?.name ?? "no technician")}`}
      title={`${customer}, ${time(start)} to ${time(end)}`}
      style={{ left, width: `calc(${place(Date.parse(end))} - ${left})`, top, height: VISIT_HEIGHT }}
      className="absolute px-[3px] py-[9px]"
    >
      <span
        className={`flex h-full gap-1.5 overflow-hidden rounded-xl px-2 py-[9px] text-[15px] leading-tight ${
          technician || done ? colours : "border-2 border-dashed border-danger bg-white text-danger"
        } ${done ? "opacity-75" : ""}`}
      >
        <Icon name={done ? "check" : icon} size={18} />
        <span className="min-w-0">
          <strong className="block truncate">{summary}</strong>
          {area}
        </span>
      </span>
    </Link>
  );
}
