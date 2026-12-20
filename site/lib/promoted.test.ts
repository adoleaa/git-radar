// Run with: node --experimental-strip-types --test lib/promoted.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { activePromotions, brokenPromotions, isActive, type Promotion } from "./promoted.ts";

const ok: Promotion = {
  sponsor: "Acme Dev Tools",
  title: "Acme Dev Tools",
  summary: "Ship faster with automated code review.",
  url: "https://acme.dev",
  starts: "2026-12-20",
  ends: "2026-12-27",
};

test("runs from the first day to the last, both included", () => {
  assert.equal(isActive(ok, "2026-12-20", "site"), true);
  assert.equal(isActive(ok, "2026-12-27", "site"), true);
  assert.equal(isActive(ok, "2026-12-24", "site"), true);
  assert.equal(isActive(ok, "2026-12-19", "site"), false, "not before it starts");
  assert.equal(isActive(ok, "2026-12-28", "site"), false, "and it stops by itself");
});

test("placements are sold separately", () => {
  const siteOnly: Promotion = { ...ok, placements: ["site"] };
  assert.equal(isActive(siteOnly, "2026-12-24", "site"), true);
  assert.equal(isActive(siteOnly, "2026-12-24", "newsletter"), false);
  // No list means the sponsor bought both.
  assert.equal(isActive(ok, "2026-12-24", "newsletter"), true);
});

test("anything malformed stays off rather than running forever", () => {
  for (const bad of [
    { ...ok, ends: "" },
    { ...ok, starts: "" },
    { ...ok, ends: "27-12-2026" },
    { ...ok, ends: "2026-12-19" }, // ends before it starts
    { ...ok, sponsor: "" },
    { ...ok, url: "" },
  ]) {
    assert.equal(isActive(bad as Promotion, "2026-12-24", "site"), false, JSON.stringify(bad));
  }
  assert.equal(isActive(undefined as unknown as Promotion, "2026-12-24", "site"), false);
});

test("the broken ones are reported so a typo is visible", () => {
  const all = [ok, { ...ok, ends: "nope" }, { ...ok, sponsor: "" }] as Promotion[];
  assert.equal(brokenPromotions(all).length, 2);
  assert.equal(brokenPromotions([ok]).length, 0);
});

test("filtering a whole list", () => {
  const all = [
    ok,
    { ...ok, sponsor: "Past Co", starts: "2026-12-01", ends: "2026-12-07" },
    { ...ok, sponsor: "Future Co", starts: "2027-01-01", ends: "2027-01-07" },
  ];
  assert.deepEqual(activePromotions(all, "2026-12-24", "site").map((p) => p.sponsor), ["Acme Dev Tools"]);
  assert.deepEqual(activePromotions([], "2026-12-24", "site"), []);
  assert.deepEqual(activePromotions(undefined as unknown as Promotion[], "2026-12-24", "site"), []);
});

test("a house promotion is still a valid, active placement", () => {
  const house: Promotion = { ...ok, sponsor: "Modalcraft", house: true };
  assert.equal(isActive(house, "2026-12-24", "site"), true);
  assert.equal(activePromotions([house], "2026-12-24", "newsletter").length, 1);
});
