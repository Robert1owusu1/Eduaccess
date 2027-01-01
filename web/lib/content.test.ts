import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import * as results from "./results.ts";
import { PARTS, QUESTIONS, STUDIES, SYSTEMS } from "./content.ts";

const read = (folder: string) => readdirSync(folder, { recursive: true, encoding: "utf8" })
  .filter((f) => f.endsWith(".tsx"))
  .map((f) => ({ f: f.replaceAll("\\", "/"), text: readFileSync(`${folder}/${f}`, "utf8") })); // Windows uses \ in paths

const pages = read("app");

test("the study's structure matches PT11", () => {
  assert.equal(QUESTIONS.length, 6);
  assert.equal(SYSTEMS.length, 4);
  assert.equal(PARTS.length, 6);
});

test("every published figure links to its source", () => {
  for (const s of STUDIES) assert.match(s.href, /^https:\/\/(arxiv\.org|doi\.org)\//);
});

test("recordings can only go to this computer", () => {
  const engine = readFileSync("lib/engine.ts", "utf8");
  assert.match(engine, /ENGINE = "http:\/\/127\.0\.0\.1:\d+"/);
  // A form must be handled by the page itself: one with an action would send what was typed.
  for (const { f, text } of [...pages, ...read("components")])
    assert.doesNotMatch(text, /\bfetch\(|https?:\/\/|localStorage|sessionStorage|<form\b(?![^>]*onSubmit)|\baction=|mailto:/, f);
});

test("the example is labelled as made up, and the site says recording has not begun", () => {
  const home = pages.find((p) => p.f === "page.tsx")!.text;
  assert.match(home, /made-up example/i);
  assert.match(home, /not recording anyone yet/i);
});

test("figures written in the text match the published scores", () => {
  const { average, helped, one, speakers } = results;
  assert.equal(speakers.length, 8);
  assert.equal(helped, "seven");
  const research = pages.find((p) => p.f === "research/page.tsx")!.text;
  for (const s of ["A", "C", "D"] as const) assert.ok(research.includes(one(average(s))), s);
  assert.ok(PARTS[1]!.text.includes(one(average("A"))) && PARTS[2]!.text.includes(one(average("C"))));
});
