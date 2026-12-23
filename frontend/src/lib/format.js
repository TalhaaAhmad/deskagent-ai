// How money, times and phone numbers look on screen. The API sends plain values.

const TIME_ZONE = "Asia/Karachi";

/** 4200 -> "Rs 4,200" */
export function rupees(amount) {
  return `Rs ${amount.toLocaleString("en-US")}`;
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

/** "03000000000" -> "0300 0000000" */
export function phone(digits) {
  return `${digits.slice(0, 4)} ${digits.slice(4)}`;
}

/** 90 -> "1.5 hours" */
export function hours(minutes) {
  const value = Math.round((minutes / 60) * 100) / 100;
  return `${value} ${value === 1 ? "hour" : "hours"}`;
}
