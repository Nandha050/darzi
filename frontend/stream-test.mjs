import assert from "node:assert/strict";
import { detector } from "./src/speech.js";

const events = [];
const mic = detector(
  null,
  (bytes) => events.push(new Int16Array(bytes)),
  () => events.push("end"),
);
const push = (value) => mic.push(new Int16Array(640).fill(value).buffer);
for (let i = 0; i < 5; i++) push(0);
assert.equal(events.length, 0);
for (let i = 0; i < 11; i++) push(1000 + i);
assert.ok(events.length > 0);
assert.ok(!events.includes("end"));
mic.flush();
mic.flush();
assert.equal(events.pop(), "end");
const audio = events.flatMap((chunk) => Array.from(chunk));
assert.equal(audio.length, 16 * 640);
for (let i = 0; i < 11; i++) assert.equal(audio[(i + 5) * 640], 1000 + i);
events.length = 0;
for (let i = 0; i < 6; i++) push(700);
for (let i = 0; i < 14; i++) push(0);
assert.equal(events.at(-1), "end");
console.log(
  "Streaming before pause, pre-roll, Finish and silence boundary passed.",
);
