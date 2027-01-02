import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { allNo, complete, type Consent, pinProblem, refused } from "./people.ts";

const words: Consent = JSON.parse(readFileSync("../research/pt11/assets/consent.json", "utf8"));
const page = readFileSync("app/profile/page.tsx", "utf8");

test("no answer is assumed", () => {
  assert.equal(complete(words.questions, {}), false);
  assert.equal(complete(words.questions, { recording: true, storage: true }), false);
  assert.equal(complete(words.questions, allNo(words.questions)), true);
  assert.doesNotMatch(page, /defaultChecked/);
});

test("only a needed question can stop a profile", () => {
  assert.deepEqual(refused(words.questions, { recording: true, storage: true, research: false }), []);
  assert.deepEqual(refused(words.questions, { recording: false, storage: true, research: true }).map((q) => q.id), ["recording"]);
});

test("recording, keeping and research are asked separately, and research can be refused", () => {
  assert.deepEqual(words.questions.map((q) => [q.id, q.needed]), [["recording", true], ["storage", true], ["research", false]]);
});

test("easy PINs are refused", () => {
  for (const bad of ["", "12345", "1234567890123", "12a456", "000000", "123456", "987654"]) assert.notEqual(pinProblem(bad), "", bad);
  for (const good of ["204816", "112233"]) assert.equal(pinProblem(good), "", good);
});

test("the browser is not asked to remember the PIN, because saved passwords can be copied to a company", () => {
  assert.doesNotMatch(page, /type="password"/);
});
