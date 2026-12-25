import assert from "node:assert/strict";
import test from "node:test";
import { clock, dayOf, daysOf, hoursWords, mondayOf } from "./schedule.js";

const at = (day, hour, minute = "00") => `2026-12-${day}T${String(hour).padStart(2, "0")}:${minute}:00+05:00`;
const work = (id, day, from = 9, to = 18) => ({ technician_id: id, start_at: at(day, from), end_at: at(day, to), blocked: false });
const off = (id, day, from = 9, to = 18, last = day) => ({
  technician_id: id,
  start_at: at(day, from),
  end_at: at(last, to),
  blocked: true,
});
const words = (entries, id = 1, date = "2026-12-24") => hoursWords(dayOf(entries, id, date).spans);

test("a week starts on Monday and has a Sunday only when somebody works then", () => {
  assert.equal(mondayOf("2026-12-24"), "2026-12-21");
  assert.equal(mondayOf("2026-12-21"), "2026-12-21");
  assert.equal(mondayOf("2026-12-27"), "2026-12-21");
  assert.equal(mondayOf("2027-01-01"), "2026-12-28");
  assert.deepEqual(daysOf("2026-12-21", [work(1, 24)]).at(-1), "2026-12-26");
  assert.equal(daysOf("2026-12-21", [work(1, 27)]).length, 7);
});

test("time off is taken from the working hours", () => {
  assert.equal(words([work(1, 24)]), "9 to 6");
  assert.equal(words([work(1, 24), off(1, 24, 13)]), "9 to 1");
  assert.equal(words([work(1, 24), off(1, 24, 13, 14)]), "9 to 1, 2 to 6");
  assert.equal(words([work(1, 24), off(1, 24)]), "");
  assert.equal(words([work(1, 24), off(1, 23, 9, 18, 25)]), "");
  assert.equal(words([work(1, 24), off(2, 24)]), "9 to 6"); // somebody else
  assert.equal(dayOf([work(1, 24), off(1, 24)], 1, "2026-12-24").planned, true);
  assert.equal(dayOf([], 1, "2026-12-24").planned, false);
});

test("a time as the server takes it", () => {
  assert.equal(clock(at(24, 9)), "09:00");
  assert.equal(clock(Date.parse(at(24, 13, "30"))), "13:30");
});
