import assert from "node:assert/strict";
import test from "node:test";
import { dayOf, daysOf, hoursWords, mondayOf, offWords, timeOff, workingDates } from "./schedule.js";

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

test("working dates leave out Sundays, unless that is the day that was chosen", () => {
  assert.deepEqual(workingDates("2026-12-26", "2026-12-28"), ["2026-12-26", "2026-12-28"]);
  assert.deepEqual(workingDates("2026-12-27", "2026-12-27"), ["2026-12-27"]);
  assert.deepEqual(workingDates("2026-12-28", "2026-12-26"), []);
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

test("time off is described in words", () => {
  const say = (entry) => offWords(entry, [work(1, 24), work(1, 25), entry]);
  assert.equal(say(off(1, 24)), "Day off");
  assert.equal(say(off(1, 24, 13)), "Leaves at 1 pm");
  assert.equal(say(off(1, 24, 9, 11)), "Comes at 11 am");
  assert.equal(say(off(1, 24, 13, 15)), "1 pm to 3 pm");
  assert.equal(say(off(1, 24, 9, 18, 25)), "Until Fri 25 Dec");
});

test("a holiday is one line for everybody", () => {
  const team = [{ id: 1 }, { id: 2 }];
  const holiday = [off(1, 25), off(2, 25)];
  assert.deepEqual(timeOff([work(1, 25), ...holiday], team), [holiday]);
  assert.deepEqual(timeOff([off(1, 25)], team), [[off(1, 25)]]);
  assert.deepEqual(timeOff([off(1, 25), off(2, 25, 13)], team).length, 2);
});
