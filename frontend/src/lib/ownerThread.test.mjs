import assert from "node:assert/strict";
import test from "node:test";
import { ownerThread } from "./ownerThread.js";

const at = (minute, second = "00") => `2026-12-23T13:${String(minute).padStart(2, "0")}:${second}+05:00`;
const say = (id, sender, text, created_at) => ({ id, sender, text, created_at });
const keys = (chat) => ownerThread({ requests: [], waiting_since: null, ...chat }).map((item) => item.key);

test("the note that the AI stopped comes after its last answer, and before what the customer wrote then", () => {
  const messages = [
    say(1, "customer", "AC se boo aa rahi hai", at(6)),
    say(2, "ai", "AC band karein", at(6, "02")),
    say(3, "customer", "Band kar diya", at(8)),
  ];
  assert.deepEqual(keys({ messages, waiting_since: at(6) }), ["m1", "m2", "stopped", "m3"]);
  assert.deepEqual(keys({ messages }), ["m1", "m2", "m3"]);
});

test("a request stands where the chat last spoke of it, and an earlier one at the top", () => {
  const messages = [
    say(1, "customer", "AC service", at(1)),
    say(2, "system", "Booking 2417 pakki hai", at(2)),
    say(3, "customer", "Shukriya", at(3)),
  ];
  const requests = [
    { id: 17, reference: "2417" },
    { id: 9, reference: "2409" },
  ];
  assert.deepEqual(keys({ messages, requests }), ["r9", "m1", "m2", "r17", "m3"]);
});
