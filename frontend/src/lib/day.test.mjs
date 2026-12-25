import assert from "node:assert/strict";
import test from "node:test";
import { hoursAround, inShort, lines, standing } from "./day.js";

const at = (hour, minute = "00") => `2026-12-23T${String(hour).padStart(2, "0")}:${minute}:00+05:00`;
const visit = (from, to, more = {}) => ({ start_at: at(from), end_at: at(to), status: "confirmed", technician: { id: 1 }, ...more });
const NOW = Date.parse(at(13, "15"));

test("a visit is done, under way, coming or without a technician", () => {
  assert.equal(standing(visit(9, 11), NOW), "done");
  assert.equal(standing(visit(13, 15), NOW), "now");
  assert.equal(standing(visit(15, 17), NOW), "next");
  assert.equal(standing(visit(15, 17, { technician: null }), NOW), "open");
  assert.equal(standing(visit(15, 17, { status: "completed" }), NOW), "done");
});

test("the day in one sentence", () => {
  const day = { is_today: true, technicians: [{ off: false }], visits: [visit(9, 11), visit(13, 15), visit(15, 17)] };
  assert.equal(inShort(day, NOW), "3 visits today. 1 is done and 1 is under way.");
  assert.equal(inShort({ ...day, visits: [visit(16, 17, { technician: null })] }, NOW), "1 visit today. 1 has no technician.");
  assert.equal(inShort({ ...day, is_today: false, visits: [visit(16, 17)] }, NOW), "1 visit.");
  assert.equal(inShort({ ...day, visits: [], technicians: [{ off: true }] }, NOW), "Everyone is off today.");
});

test("the hours hold every visit, and overlapping visits go below each other", () => {
  assert.equal(hoursAround([at(9, "30"), at(17, "15"), null]).hours.length, 9);
  assert.equal(hoursAround([null]), null);
  assert.deepEqual(lines([visit(9, 11), visit(10, 12), visit(11, 13)]).map((line) => line.length), [2, 1]);
});
