import assert from "node:assert/strict";
import test from "node:test";
import { day, hours, phone, rupees, time } from "./format.js";

test("values look like the design", () => {
  assert.equal(rupees(4200), "Rs 4,200");
  assert.equal(time("2026-12-24T15:00:00+05:00"), "3:00 pm");
  assert.equal(day("2026-12-24T15:00:00+05:00"), "Thu 24 Dec");
  assert.equal(phone("03000000000"), "0300 0000000");
  assert.equal(hours(90), "1.5 hours");
  assert.equal(hours(60), "1 hour");
});

test("times use the business's time zone, whatever offset arrives", () => {
  assert.equal(day("2026-12-24T20:00:00+00:00"), "Fri 25 Dec");
  assert.equal(time("2026-12-24T20:00:00+00:00"), "1:00 am");
});
