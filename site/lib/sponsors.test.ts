import test from "node:test";
import assert from "node:assert/strict";
import { initials } from "./sponsors.ts";

test("a company suffix does not get a letter of its own", () => {
  assert.equal(initials("Acme Inc"), "AC");
  assert.equal(initials("Acme Ltd."), "AC");
  assert.equal(initials("Vercel GmbH"), "VE");
});

test("two real words give one letter each", () => {
  assert.equal(initials("Vibe Coding Academy"), "VC");
  assert.equal(initials("Ship/It Weekly"), "SI");
});

test("one word gives its first two letters", () => {
  assert.equal(initials("Supabase"), "SU");
});

test("a name of only a suffix still gets a mark rather than nothing", () => {
  assert.equal(initials("Inc"), "I");
  assert.equal(initials(""), "?");
});
