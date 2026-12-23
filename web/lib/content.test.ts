import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { PARTS, QUESTIONS, STUDIES, SYSTEMS } from "./content.ts";

const pages = readdirSync("app", { recursive: true, encoding: "utf8" })
  .filter((f) => f.endsWith(".tsx"))
  .map((f) => ({ f, text: readFileSync(`app/${f}`, "utf8") }));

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
  for (const { f, text } of pages) assert.doesNotMatch(text, /\bfetch\(|https?:\/\/|localStorage|<form\b|mailto:/, f);
});

test("the example is labelled as made up, and the site says recording has not begun", () => {
  const home = pages.find((p) => p.f === "about/page.tsx")!.text;
  assert.match(home, /made-up example/i);
  assert.match(home, /not recording anyone yet/i);
});
