// One day of visits, for the timeline of Home and the team card.

const HOUR = 60 * 60 * 1000;

/** The whole hours that hold all of these times: { from, to, hours: [ms] }. null without any. */
export function hoursAround(times) {
  const moments = times.filter(Boolean).map((time) => Date.parse(time));
  if (!moments.length) return null;
  const from = Math.floor(Math.min(...moments) / HOUR) * HOUR;
  const to = Math.ceil(Math.max(...moments) / HOUR) * HOUR;
  return { from, to, hours: Array.from({ length: (to - from) / HOUR }, (_, n) => from + n * HOUR) };
}

/** Where a visit stands: done, open (nobody goes yet), now or next. */
export function standing(visit, now) {
  if (visit.status === "completed") return "done";
  if (!visit.technician) return "open";
  if (Date.parse(visit.end_at) <= now) return "done";
  return Date.parse(visit.start_at) <= now ? "now" : "next";
}

/** Puts visits that overlap below each other. Returns a list of lines. */
export function lines(visits) {
  const found = [];
  for (const visit of visits) {
    const line = found.find((other) => Date.parse(other.at(-1).end_at) <= Date.parse(visit.start_at));
    if (line) line.push(visit);
    else found.push([visit]);
  }
  return found;
}

const count = (n, one, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** "8 visits today. 4 are done and 1 is under way." */
export function inShort({ visits, technicians, is_today: isToday }, now) {
  const day = isToday ? " today" : "";
  if (!visits.length) {
    return technicians.length && technicians.every((person) => person.off) ? `Everyone is off${day}.` : `No visits${day}.`;
  }
  const of = (kind) => visits.filter((visit) => standing(visit, now) === kind).length;
  const [done, under, open] = [of("done"), of("now"), of("open")];
  const more = [
    done && `${done} ${done === 1 ? "is" : "are"} done`,
    under && `${under} ${under === 1 ? "is" : "are"} under way`,
    open && `${open} ${open === 1 ? "has" : "have"} no technician`,
  ].filter(Boolean);
  const words = more.length > 1 ? `${more.slice(0, -1).join(", ")} and ${more.at(-1)}` : more[0];
  return `${count(visits.length, "visit")}${day}.${words ? ` ${words}.` : ""}`;
}
