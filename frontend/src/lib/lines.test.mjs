import assert from "node:assert/strict";
import { test } from "node:test";
import { readLines } from "./lines.js";

async function read(...pieces) {
  const encoder = new TextEncoder();
  const body = new ReadableStream({
    start(stream) {
      for (const piece of pieces) stream.enqueue(typeof piece === "string" ? encoder.encode(piece) : piece);
      stream.close();
    },
  });
  const found = [];
  for await (const line of readLines(body)) found.push(line);
  return found;
}

test("lines arrive whole, in pieces, or several at once", async () => {
  assert.deepEqual(await read('{"a":1}\n', '{"b"', ":2}\n"), [{ a: 1 }, { b: 2 }]);
  assert.deepEqual(await read('{"a":1}\n{"b":2}\n{"c":3}'), [{ a: 1 }, { b: 2 }, { c: 3 }]);
  assert.deepEqual(await read(), []);
});

test("an Urdu letter can be cut in half", async () => {
  const bytes = new TextEncoder().encode('{"a":"جی"}\n');
  assert.deepEqual(await read(bytes.slice(0, 7), bytes.slice(7)), [{ a: "جی" }]);
});
