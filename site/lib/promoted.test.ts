import test from "node:test";
import assert from "node:assert/strict";
import { isActive, activePromotions, brokenPromotions, problem, type Promotion } from "./promoted.ts";

const ok: Promotion = {
  sponsor: "Acme Inc",
  repo: "acme/devtools",
  pitch: "A faster way to ship.",
  starts: "2026-12-20",
  ends: "2026-12-27",
};

test("a placement runs on both its first and its last day", () => {
  assert.equal(isActive(ok, "2026-12-20", "site"), true);
  assert.equal(isActive(ok, "2026-12-27", "site"), true);
  assert.equal(isActive(ok, "2026-12-19", "site"), false);
  assert.equal(isActive(ok, "2026-12-28", "site"), false);
});

test("a placement must name a GitHub repository", () => {
  assert.match(problem({ ...ok, repo: "" })!, /not a GitHub repository/);
  assert.match(problem({ ...ok, repo: "acme" })!, /not a GitHub repository/);
  assert.match(problem({ ...ok, repo: "https://acme.dev" })!, /not a GitHub repository/);
  assert.equal(problem({ ...ok, repo: "Acme-Inc/dev.tools_2" }), null);
});

test("free text is not for sale: no title, summary or arbitrary copy", () => {
  // A placement carries one sentence. Anything longer is a configuration error, not an ad.
  assert.match(problem({ ...ok, pitch: "x".repeat(201) })!, /over the 200 limit/);
  assert.match(problem({ ...ok, pitch: "" })!, /no pitch/);
});

test("a malformed date means the placement never runs, rather than runs forever", () => {
  for (const bad of [{ starts: "20-12-2026" }, { ends: "" }, { starts: "2026-12-27", ends: "2026-12-20" }]) {
    const p = { ...ok, ...bad } as Promotion;
    assert.equal(isActive(p, "2026-12-22", "site"), false);
    assert.equal(brokenPromotions([p]).length, 1);
  }
});

test("a placement can be sold for one surface only", () => {
  const siteOnly: Promotion = { ...ok, placements: ["site"] };
  assert.equal(isActive(siteOnly, "2026-12-22", "site"), true);
  assert.equal(isActive(siteOnly, "2026-12-22", "newsletter"), false);
});

test("with no placements named, a placement runs on both", () => {
  assert.equal(isActive(ok, "2026-12-22", "site"), true);
  assert.equal(isActive(ok, "2026-12-22", "newsletter"), true);
});

test("activePromotions keeps only what is running today", () => {
  const past: Promotion = { ...ok, repo: "old/thing", starts: "2026-01-01", ends: "2026-02-01" };
  const live = activePromotions([past, ok], "2026-12-22", "site");
  assert.deepEqual(live.map((p) => p.repo), ["acme/devtools"]);
});

test("a broken placement is reported with the reason, so a typo is findable", () => {
  const broken = brokenPromotions([{ ...ok, ends: "nope" }]);
  assert.equal(broken.length, 1);
  assert.match(broken[0].why, /end date/);
  assert.equal(broken[0].promo.sponsor, "Acme Inc");
});

test("a good placement is reported as fine", () => {
  assert.equal(problem(ok), null);
  assert.deepEqual(brokenPromotions([ok]), []);
});
