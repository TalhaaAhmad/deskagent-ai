import assert from "node:assert/strict";
import test from "node:test";
import { merge, partOf, threadOf } from "./thread.js";

const m = (id, sender, text, more = {}) => ({ id, sender, text, tap: null, work: null, card: null, ...more });
const kinds = (items) => items.map((item) => item.kind);

test("a finished tap folds into one line, and only the newest of its kind can be changed", () => {
  const messages = [
    m(1, "customer", "AC service"),
    m(2, "ai", "Kis waqt?", { work: "Khali waqt dekhe", card: "times" }),
    m(3, "customer", "Thu 24 Dec, 3:00 pm", { tap: "choose_slot" }),
    m(4, "customer", "Waqt badlein", { tap: "change_time" }),
    m(5, "customer", "Sat 26 Dec, 9:00 am", { tap: "choose_slot" }),
    m(6, "customer", "Gree remote x 2", { tap: "set_quantity" }),
  ];
  const items = threadOf(messages, { canEdit: true });
  assert.deepEqual(kinds(items), ["words", "work", "say", "folded", "folded"]);
  assert.deepEqual(items.slice(3).map((item) => item.edit), [null, "change_time"]);
  assert.equal(threadOf(messages).at(-1).edit, null);
});

test("the newest address is shown as it was saved", () => {
  const messages = [
    m(1, "customer", "Ahmed, hose 2, Saddar", { tap: "details" }),
    m(2, "customer", "Ahmed, hose 14, Saddar", { tap: "details" }),
  ];
  const texts = (options) => threadOf(messages, options).map((item) => item.text);
  assert.deepEqual(texts({ details: "Ahmed, House 14, Saddar" }), ["Ahmed, hose 2, Saddar", "Ahmed, House 14, Saddar"]);
  assert.deepEqual(texts(), ["Ahmed, hose 2, Saddar", "Ahmed, hose 14, Saddar"]);
});

test("the booking is shown once, where the chat last spoke of it", () => {
  const messages = [
    m(1, "system", "Booking confirm ho gayi. Aap ka number 2417 hai."),
    m(2, "customer", "waqt badal dein"),
    m(3, "system", "Waqt badal gaya. Booking 2417 ab Saturday 26 December, 10:00 am par hai."),
    m(4, "system", "Ye waqt ab available nahi hai."),
  ];
  assert.deepEqual(kinds(threadOf(messages, { request: { reference: "2417" } })), ["work", "words", "work", "booking", "note"]);
  assert.deepEqual(kinds(threadOf(messages)), ["note", "words", "note", "note"]);
});

test("the greeting is left out", () => {
  assert.deepEqual(threadOf([m(1, "ai", "Assalam o alaikum")]), []);
  assert.deepEqual(kinds(threadOf([m(1, "ai", "Assalam o alaikum"), m(2, "customer", "salam")])), ["words"]);
});

test("danger and people have their own look", () => {
  const messages = [m(0, "customer", "jalne ki boo"), m(1, "ai", "Khatarnak", { card: "danger", work: "Team ko bata diya" }), m(2, "person", "Main aa raha hoon")];
  assert.deepEqual(kinds(threadOf(messages)), ["words", "work", "danger", "person"]);
});

test("a voice message and its answer are voice messages", () => {
  const messages = [m(1, "customer", "AC service", { voice: true }), m(2, "ai", "Kab?", { voice: true, work: "Dekha" }), m(3, "customer", "kal", { voice: false })];
  assert.deepEqual(threadOf(messages).map(({ kind, voice }) => [kind, voice]), [["words", true], ["work", undefined], ["say", true], ["words", undefined]]);
});

test("the server's answer decides which part is live", () => {
  const screen = { state: "collecting", days: [], draft: null, change: null, form: false, request: null, messages: [] };
  assert.equal(partOf(screen), null);
  assert.equal(partOf({ ...screen, state: "choosing_slot", days: [{}] }), "times");
  assert.equal(partOf({ ...screen, form: true, draft: {} }), "details");
  assert.equal(partOf({ ...screen, products: [{}] }), "products");
  assert.equal(partOf({ ...screen, state: "handed_over", services: [{}] }), null);
  assert.equal(partOf({ ...screen, state: "confirmed", request: {} }), null); // it is in the thread already
  assert.equal(partOf({ ...screen, state: "confirmed", request: {}, messages: [{ card: "booking" }] }), "booking");
});

test("a message that was shown early is replaced by the saved one", () => {
  const early = { ...m("x", "customer", "salam"), unsaved: true };
  assert.deepEqual(merge([early], [m(5, "customer", "salam")]).map((message) => message.id), [5]);
  assert.equal(merge([m(5, "customer", "salam")], [m(5, "customer", "salam")]).length, 1);
});
