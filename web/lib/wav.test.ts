import assert from "node:assert/strict";
import { test } from "node:test";
import { encodeWav } from "./wav.ts";

test("WAV has the right header, length and limits", () => {
  const v = new DataView(encodeWav(new Float32Array([0, 1, -1, 5])));
  assert.equal(String.fromCharCode(v.getUint8(0), v.getUint8(1), v.getUint8(2), v.getUint8(3)), "RIFF");
  assert.equal(v.byteLength, 44 + 8);
  assert.equal(v.getUint32(24, true), 16_000);
  assert.deepEqual([0, 1, 2, 3].map((i) => v.getInt16(44 + i * 2, true)), [0, 32767, -32767, 32767]);
});
