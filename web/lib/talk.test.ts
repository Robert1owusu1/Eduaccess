import assert from "node:assert/strict";
import { test } from "node:test";
import { firstSystem, otherWords, pickVoice, replaceWord, sameWords, toWords, withoutLoops } from "./talk.ts";

test("the other system's word is offered only where the two differ", () => {
  assert.deepEqual(otherWords(toWords("I need some daughter."), toWords("i need some water")), [null, null, null, "water"]);
  assert.deepEqual(otherWords(toWords("need water"), toWords("I need the water")), [null, null]);
  assert.deepEqual(otherWords(toWords("I need water"), []), [null, null, null]);
  assert.deepEqual(otherWords(toWords("I knee water"), toWords("I need some water")), [null, "need", null]);
  assert.deepEqual(otherWords([], toWords("hello")), []);
});

test("capital letters and full stops do not count as a difference", () => {
  assert.ok(sameWords(toWords("Hello, Ama."), toWords("hello ama")));
  assert.ok(!sameWords(toWords("I can"), toWords("I can't")));
});

test("a word can be changed, split or removed", () => {
  const w = ["I", "knee", "water"];
  assert.deepEqual(replaceWord(w, 1, " need "), ["I", "need", "water"]);
  assert.deepEqual(replaceWord(w, 1, "need some"), ["I", "need", "some", "water"]);
  assert.deepEqual(replaceWord(w, 1, ""), ["I", "water"]);
  assert.deepEqual(w, ["I", "knee", "water"]);
});

test("words are never read by a voice that uses the internet", () => {
  const v = (lang: string, localService: boolean) => ({ lang, localService });
  assert.equal(pickVoice([v("en-GB", false), v("fr-FR", true)]), null);
  assert.equal(pickVoice([]), null);
  const own = v("en-US", true), near = v("en_GB", true);
  assert.equal(pickVoice([v("en-GB", false), own]), own);
  assert.equal(pickVoice([own, near]), near);
});

test("a system that is stuck does not fill the screen", () => {
  const short = (s: string) => withoutLoops(toWords(s)).join(" ");
  assert.equal(short("my name is " + "yellow, ".repeat(40) + "green"), "my name is yellow, green");
  assert.equal(short("I see " + "the old man ".repeat(9)), "I see the old man");
  assert.equal(short("usbatic" + "us".repeat(60)), "usbaticus");
  for (const s of ["No no no no", "bye bye", "a very very very long day", "Mississippi", ""]) assert.equal(short(s), s);
});

test("the personalised system comes first only when the check chose it", () => {
  const scores = { clips: 81, words: 227, general_errors: 20, personalised_errors: 11 };
  assert.equal(firstSystem("F03", { system: "C", ...scores }).personalised, true);
  const kept = firstSystem("M03", { system: "A", ...scores });
  assert.equal(kept.personalised, false);
  assert.match(kept.why, /81 .* 11 errors .* 20, .*not clearly better/);
  assert.equal(firstSystem("F01").personalised, false); // never checked
  assert.match(firstSystem("F01").why, /not been checked/);
  assert.deepEqual(firstSystem(""), { personalised: false, why: "" });
});
