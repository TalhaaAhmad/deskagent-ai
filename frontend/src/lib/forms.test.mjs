import assert from "node:assert/strict";
import test from "node:test";
import { changes, withItem, words } from "./forms.js";

test("words are split at commas, without empty parts", () => {
  assert.deepEqual(words(" Capacitor, kapasitor ,, "), ["Capacitor", "kapasitor"]);
  assert.deepEqual(words(""), []);
});

test("only what changed is sent", () => {
  const item = { id: 1, name: "AC service", other_names: ["AC wash"], price: 2500, size: null };
  assert.deepEqual(changes(item, { name: "AC service", other_names: ["AC wash"], price: 2700, size: null }), { price: 2700 });
  assert.deepEqual(changes(item, { other_names: ["AC wash", "Safai"] }), { other_names: ["AC wash", "Safai"] });
  assert.deepEqual(changes(item, { name: "AC service" }), {});
});

test("a saved item takes its place in the list", () => {
  assert.deepEqual(withItem([{ id: 1, n: 1 }, { id: 2, n: 2 }], { id: 1, n: 9 }), [{ id: 1, n: 9 }, { id: 2, n: 2 }]);
  assert.deepEqual(withItem([{ id: 1 }], { id: 3 }), [{ id: 1 }, { id: 3 }]);
});
