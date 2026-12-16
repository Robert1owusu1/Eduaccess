import assert from "node:assert/strict";
import { test } from "node:test";
import { generatePin, isValidCode, learnerEmail, normalizeCode, pct, suggestCode } from "./learner-accounts.ts";

test("codes are normalised and validated", () => {
  assert.equal(normalizeCode("  b5 gold 01 "), "B5-GOLD-01");
  assert.ok(isValidCode("B5-7KQ2"));
  assert.ok(!isValidCode("b5"));
  assert.ok(!isValidCode("B5_01"));
  assert.ok(!isValidCode("A".repeat(17)));
});

test("learner email is synthetic and undeliverable", () => {
  assert.equal(learnerEmail("B5-7KQ2"), "b5-7kq2@learners.eduaccess.invalid");
  assert.throws(() => learnerEmail("bad code!"));
});

test("PINs are 6 digits and never trivial", () => {
  for (let i = 0; i < 2000; i++) {
    const pin = generatePin();
    assert.match(pin, /^\d{6}$/);
    assert.ok(!/^(\d)\1{5}$/.test(pin));
    assert.notEqual(pin, "123456");
  }
});

test("suggested codes are valid and avoid ambiguous characters", () => {
  for (let i = 0; i < 200; i++) {
    const c = suggestCode("b5");
    assert.ok(isValidCode(c), c);
    assert.ok(!/[01OI]/.test(c.slice(3)), c);
  }
});

test("percent formatting", () => {
  assert.equal(pct(0.456), "46%");
  assert.equal(pct(null), "—");
});
