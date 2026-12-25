// The owner's week: working hours minus time off, for the Schedule page. The server decides what can be booked.

import { day, moveDate, noon, time } from "./format.js";

const DAY = 24 * 60 * 60 * 1000;
const startOf = (date) => Date.parse(`${date}T00:00:00+05:00`);

/** The Monday of the week this date is in: "2026-12-24" -> "2026-12-21" */
export function mondayOf(date) {
  return moveDate(date, -((new Date(noon(date)).getUTCDay() + 6) % 7));
}

/** Monday to Saturday, and Sunday too when somebody works then. */
export function daysOf(monday, entries) {
  const days = [0, 1, 2, 3, 4, 5, 6].map((n) => moveDate(monday, n));
  const works = entries.some((entry) => !entry.blocked && Date.parse(entry.start_at) >= startOf(days[6]));
  return works ? days : days.slice(0, 6);
}

/** Every date from the first to the last, without Sundays unless only one day is meant. */
export function workingDates(first, last) {
  if (first === last) return [first];
  const dates = [];
  for (let date = first; date <= last; date = moveDate(date, 1)) {
    if (new Date(noon(date)).getUTCDay() !== 0) dates.push(date);
  }
  return dates;
}

/** The entries of one technician that touch this day, as moments on it. */
function onDay(entries, technicianId, date) {
  const begins = startOf(date);
  const mine = entries.filter((entry) => entry.technician_id === technicianId);
  const parts = mine.map(({ start_at: start, end_at: end, blocked }) => ({
    start: Math.max(Date.parse(start), begins),
    end: Math.min(Date.parse(end), begins + DAY),
    blocked,
  }));
  return parts.filter((part) => part.start < part.end);
}

/** Working hours without the time off: [{ start, end }]. planned is false when there are no working hours at all. */
export function dayOf(entries, technicianId, date) {
  const parts = onDay(entries, technicianId, date);
  const work = parts.filter((part) => !part.blocked);
  let spans = work.map(({ start, end }) => ({ start, end }));
  for (const off of parts.filter((part) => part.blocked)) {
    spans = spans
      .flatMap(({ start, end }) => [
        { start, end: Math.min(end, off.start) },
        { start: Math.max(start, off.end), end },
      ])
      .filter((span) => span.start < span.end);
  }
  return {
    planned: work.length > 0,
    opens: Math.min(...work.map((part) => part.start)),
    closes: Math.max(...work.map((part) => part.end)),
    spans: spans.sort((a, b) => a.start - b.start),
  };
}

/** "9", "1:30": short, for a small box where the day makes clear which half is meant */
const short = (at) => time(at).replace(":00", "").replace(/ [ap]m$/, "");

/** "9 to 1, 2 to 6" */
export function hoursWords(spans) {
  return spans.map(({ start, end }) => `${short(start)} to ${short(end)}`).join(", ");
}

const clock = (at) => time(at).replace(":00", "");

/** What time off means that day: "Day off", "Leaves at 1 pm", "Comes at 11 am", "1 pm to 3 pm", "Until Mon 28 Dec" */
export function offWords(entry, entries) {
  const start = Date.parse(entry.start_at);
  const end = Date.parse(entry.end_at);
  if (day(start) !== day(end - 1)) return `Until ${day(end - 1)}`;
  const date = new Date(start).toLocaleDateString("en-CA", { timeZone: "Asia/Karachi" });
  const { planned, opens, closes } = dayOf(entries, entry.technician_id, date);
  if (!planned || (start <= opens && end >= closes)) return "Day off";
  if (end >= closes) return `Leaves at ${clock(start)}`;
  if (start <= opens) return `Comes at ${clock(end)}`;
  return `${clock(start)} to ${clock(end)}`;
}

/** The time off of the week. The same hours for everybody become one line. team is who can be given visits. */
export function timeOff(entries, team) {
  const groups = Map.groupBy(
    entries.filter((entry) => entry.blocked),
    (entry) => `${entry.start_at} ${entry.end_at}`,
  );
  return [...groups.values()].flatMap((group) => {
    const everyone = team.length > 1 && team.every((person) => group.some((entry) => entry.technician_id === person.id));
    return everyone ? [group] : group.map((entry) => [entry]);
  });
}
