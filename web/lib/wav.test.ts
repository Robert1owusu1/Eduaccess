import assert from "node:assert/strict";
import { test } from "node:test";
import { encodeWav, RATE, splitSpeech } from "./wav.ts";

test("WAV has the right header, length and limits", () => {
  const v = new DataView(encodeWav(new Float32Array([0, 1, -1, 5])));
  assert.equal(String.fromCharCode(v.getUint8(0), v.getUint8(1), v.getUint8(2), v.getUint8(3)), "RIFF");
  assert.equal(v.byteLength, 44 + 8);
  assert.equal(v.getUint32(24, true), 16_000);
  assert.deepEqual([0, 1, 2, 3].map((i) => v.getInt16(44 + i * 2, true)), [0, 32767, -32767, 32767]);
});

/** Loud sound, with silence between the given seconds. */
const speech = (seconds: number, ...quiet: [number, number][]) =>
  new Float32Array(seconds * RATE).map((_, i) => (quiet.some(([a, b]) => i >= a * RATE && i < b * RATE) ? 0 : Math.sin(i / 9) / 3));

test("speech that fits in 30 seconds is not touched", () => {
  const s = speech(30, [14, 16]);
  assert.deepEqual(splitSpeech(s), [s]);
  assert.equal(splitSpeech(speech(2, [0, 2])).length, 1); // silence still reaches the engine, which explains it
});

test("long speech is cut in the pauses, and nothing is lost", () => {
  const s = speech(70, [5, 6], [20, 21], [44, 45]);
  const parts = splitSpeech(s);
  assert.equal(parts.length, 3);
  assert.ok(parts.every((p) => p.length <= 29 * RATE));
  const cuts = [parts[0]!.length / RATE, (parts[0]!.length + parts[1]!.length) / RATE];
  assert.ok(cuts[0]! > 20 && cuts[0]! < 21 && cuts[1]! > 44 && cuts[1]! < 45, String(cuts));
  assert.deepEqual(Float32Array.from(parts.flatMap((p) => [...p])), s);
});

test("speech with no pause at all is still cut in time, and silent parts are left out", () => {
  const nonstop = splitSpeech(speech(100));
  assert.ok(nonstop.every((p) => p.length <= 29 * RATE));
  assert.equal(nonstop.reduce((n, p) => n + p.length, 0), 100 * RATE);
  assert.ok(splitSpeech(speech(90, [10, 90])).length === 1);
});
