import assert from "node:assert/strict";
import { test } from "node:test";
import { onOwnComputer } from "./engine.ts";

test("only a local page may contact the speech engine", () => {
  for (const host of ["localhost", "127.0.0.1"]) assert.ok(onOwnComputer(host));
  for (const host of ["eduacces.vercel.app", "localhost.example.com", ""]) assert.ok(!onOwnComputer(host));
});
