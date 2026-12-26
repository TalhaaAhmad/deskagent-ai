import assert from "node:assert/strict";
import test from "node:test";
import { barsOf, clock, recordingType, wavOf } from "./recording.js";

test("every browser records in a type that the server knows", () => {
  assert.equal(recordingType(() => true), "audio/webm;codecs=opus");
  assert.equal(recordingType((type) => type === "audio/mp4"), "audio/mp4"); // Safari
  assert.equal(recordingType(() => false), null);
});

test("the time of a recording", () => {
  assert.equal(clock(5), "0:05");
  assert.equal(clock(60), "1:00");
});

test("the bars of a voice message", () => {
  assert.deepEqual(barsOf([0.1, -0.2, 0.4, 0], 2), [0.5, 1]);
  assert.deepEqual(barsOf([0.001, 0, 0, 0], 2), [0, 0]); // silence isn't made loud
  assert.equal(barsOf([0.5], 40).length, 40); // shorter than its picture
});

test("a sound that every browser plays", () => {
  const view = new DataView(wavOf([0, 1, -2], 24000));
  assert.equal(view.byteLength, 44 + 6);
  assert.equal(view.getUint32(24, true), 24000);
  assert.deepEqual([44, 46, 48].map((at) => view.getInt16(at, true)), [0, 32767, -32767]);
});
