// How money, times and phone numbers look on screen. The API sends plain values.

const TIME_ZONE = "Asia/Karachi";

/** 4200 -> "4,200", for a list where the total says Rs */
export function amount(value) {
  return value.toLocaleString("en-US");
}

/** 4200 -> "Rs 4,200" */
export function rupees(value) {
  return `Rs ${amount(value)}`;
}

/** "2026-12-24T15:00:00+05:00" -> "3:00 pm" */
export function time(iso) {
  return new Date(iso)
    .toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: TIME_ZONE })
    .replace(/\s/g, " ")
    .toLowerCase();
}

/** "2026-12-24T15:00:00+05:00" -> "Thu 24 Dec" */
export function day(iso) {
  const part = (options) => new Date(iso).toLocaleDateString("en-US", { ...options, timeZone: TIME_ZONE });
  return `${part({ weekday: "short" })} ${part({ day: "numeric" })} ${part({ month: "short" })}`;
}

/** The address with its area. Many people already write the area in their address, and then it isn't said twice. */
export function place({ address, area }) {
  return address.toLowerCase().includes(area.toLowerCase()) ? address : `${address}, ${area}`;
}

const DAY = 24 * 60 * 60 * 1000;

/** 0 for today, 1 for tomorrow, otherwise null. now is only for the tests. */
export function daysAway(iso, now = Date.now()) {
  if (day(iso) === day(now)) return 0;
  return day(iso) === day(now + DAY) ? 1 : null;
}

/** "2026-12-24T15:00:00+05:00" -> "Thursday 24 December" */
export function longDay(iso) {
  const part = (options) => new Date(iso).toLocaleDateString("en-US", { ...options, timeZone: TIME_ZONE });
  return `${part({ weekday: "long" })} ${part({ day: "numeric" })} ${part({ month: "long" })}`;
}

/** "Today, 3:00 pm", "Tomorrow, 3:00 pm" or "Sat 26 Dec, 3:00 pm" */
export function when(iso, now = Date.now()) {
  return `${["Today", "Tomorrow"][daysAway(iso, now)] ?? day(iso)}, ${time(iso)}`;
}

/** The date some days later: ("2026-12-31", 1) -> "2027-01-01" */
export function moveDate(date, days) {
  return new Date(Date.parse(noon(date)) + days * DAY).toLocaleDateString("en-CA", { timeZone: TIME_ZONE });
}

/** How long ago: "now", "4 min", "2 h" or "3 days" */
export function ago(iso, now = Date.now()) {
  const minutes = Math.max(0, Math.floor((now - new Date(iso)) / 60000));
  if (minutes < 1) return "now";
  if (minutes < 60) return `${minutes} min`;
  if (minutes < 24 * 60) return `${Math.floor(minutes / 60)} h`;
  const days = Math.floor(minutes / (24 * 60));
  return `${days} ${days === 1 ? "day" : "days"}`;
}

/** The same inside a sentence: "today, 3:00 pm" */
export function whenInText(iso, now = Date.now()) {
  return when(iso, now).replace(/^To/, "to");
}

/** A date without a time, "2026-12-24", as a moment on that day for the functions above. */
export function noon(date) {
  return `${date}T12:00:00+05:00`;
}

/** "03000000000" -> "0300 0000000" */
export function phone(digits) {
  return `${digits.slice(0, 4)} ${digits.slice(4)}`;
}

/** 90 -> "1.5 hours" */
export function hours(minutes) {
  const value = Math.round((minutes / 60) * 100) / 100;
  return `${value} ${value === 1 ? "hour" : "hours"}`;
}
