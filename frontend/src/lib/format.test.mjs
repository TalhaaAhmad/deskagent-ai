import assert from "node:assert/strict";
import test from "node:test";
import { ago, day, daysAway, hours, longDay, moveDate, noon, phone, place, rupees, time, when, whenInText } from "./format.js";

test("values look like the design", () => {
  assert.equal(rupees(4200), "Rs 4,200");
  assert.equal(time("2026-12-24T15:00:00+05:00"), "3:00 pm");
  assert.equal(day("2026-12-24T15:00:00+05:00"), "Thu 24 Dec");
  assert.equal(phone("03000000000"), "0300 0000000");
  assert.equal(hours(90), "1.5 hours");
  assert.equal(hours(60), "1 hour");
});

test("an area is said once", () => {
  assert.equal(place({ address: "House 14, Street 6", area: "Hayatabad" }), "House 14, Street 6, Hayatabad");
  assert.equal(place({ address: "House 14, hayatabad Phase 3", area: "Hayatabad" }), "House 14, hayatabad Phase 3");
});

test("times use the business's time zone, whatever offset arrives", () => {
  assert.equal(day("2026-12-24T20:00:00+00:00"), "Fri 25 Dec");
  assert.equal(time("2026-12-24T20:00:00+00:00"), "1:00 am");
});

test("today and tomorrow are named", () => {
  const now = Date.parse("2026-12-23T23:30:00+05:00");
  assert.equal(when("2026-12-23T09:00:00+05:00", now), "Today, 9:00 am");
  assert.equal(when("2026-12-24T09:00:00+05:00", now), "Tomorrow, 9:00 am");
  assert.equal(when("2026-12-26T09:00:00+05:00", now), "Sat 26 Dec, 9:00 am");
  assert.equal(whenInText("2026-12-24T09:00:00+05:00", now), "tomorrow, 9:00 am");
  assert.equal(whenInText("2026-12-26T09:00:00+05:00", now), "Sat 26 Dec, 9:00 am");
  assert.equal(daysAway("2026-12-26T09:00:00+05:00", now), null);
  assert.equal(longDay(noon("2026-12-26")), "Saturday 26 December");
});

test("how long ago", () => {
  const now = Date.parse("2026-12-23T13:00:30+05:00");
  assert.equal(ago("2026-12-23T13:00:10+05:00", now), "now");
  assert.equal(ago("2026-12-23T12:56:00+05:00", now), "4 min");
  assert.equal(ago("2026-12-23T10:59:00+05:00", now), "2 h");
  assert.equal(ago("2026-12-22T12:00:00+05:00", now), "1 day");
});

test("the day before and after", () => {
  assert.equal(moveDate("2026-12-31", 1), "2027-01-01");
  assert.equal(moveDate("2026-03-01", -1), "2026-02-28");
});
