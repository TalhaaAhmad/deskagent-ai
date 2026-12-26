import assert from "node:assert/strict";
import test from "node:test";
import { addWords, clock, recordingType } from "./recording.js";

test("every browser records in a type that the server knows", () => {
  assert.equal(recordingType(() => true), "audio/webm;codecs=opus");
  assert.equal(recordingType((type) => type === "audio/mp4"), "audio/mp4"); // Safari
  assert.equal(recordingType(() => false), null);
});

test("the time of a recording", () => {
  assert.equal(clock(5), "0:05");
  assert.equal(clock(60), "1:00");
});

test("spoken words go after the written ones", () => {
  assert.equal(addWords("", "AC service"), "AC service");
  assert.equal(addWords("Kal ", "3 baje"), "Kal 3 baje");
});
