import assert from "node:assert/strict";
import test from "node:test";
import { forServer, isYes, pageOf, waitingPlan } from "./assistant.js";

const plan = { steps: [{ do: "assign", request_id: 5 }], shown: [{ title: "Send Usman to Rabia" }] };
const asked = { sender: "owner", text: "Send Usman" };
const answer = (more) => ({ sender: "ai", text: "This sends Usman.", plan, ...more });

test("only a clear yes approves a plan by words", () => {
  for (const yes of ["yes", "Haan kar do", "Ok, do it", "ji theek hai", "ٹھیک ہے", "Yes that is correct"]) assert.ok(isYes(yes), yes);
  for (const no of ["no", "yes but at 5", "haan lekin Usman ko", "ok?", "", "do it", "thanks"]) assert.ok(!isYes(no), no);
});

test("the AI hears what happened to each plan", () => {
  const last = (entry) => forServer([asked, entry]).at(-1).text;
  assert.match(last(answer()), /waits for the owner's yes.*"request_id":5/);
  assert.match(last(answer({ result: "done" })), /approved the plan, and it is done: Send Usman to Rabia/);
  assert.match(last(answer({ result: "no" })), /said no/);
  const [, , first] = forServer([asked, answer(), asked, answer()]);
  assert.match(first.text, /replaced by a newer one/);
});

test("only the newest plan can still get a yes", () => {
  assert.equal(waitingPlan([asked, answer(), asked, answer()]), 3);
  assert.equal(waitingPlan([asked, answer(), asked, answer({ result: "no" })]), -1);
  assert.equal(waitingPlan([asked]), -1);
});

test("the page and what is open on it", () => {
  assert.deepEqual(pageOf("/owner/chats", "?id=11"), { name: "chats", id: 11 });
  assert.deepEqual(pageOf("/owner", ""), { name: "home", id: null });
});
