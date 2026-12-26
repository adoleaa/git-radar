import test from "node:test";
import assert from "node:assert/strict";
import { itemListLd, repoLd, serialize, websiteLd } from "./jsonld.ts";

const site = { name: "Git Radar", url: "https://git-radar.com", tagline: "t", owner: "Adole Ahmed" };
const repo = {
  id: "acme/tool", owner: "acme", name: "tool", title: "tool", summary: "Does one thing.",
  url: "https://github.com/acme/tool", language: "Rust", license: "MIT", created_at: "2026-12-01T10:00:00Z",
  stars: 999, stars_7d: 50,
} as const;

test("a repo is described with what the page shows, and no popularity figures", () => {
  const ld = repoLd(site, { ...repo });
  assert.equal(ld["@type"], "SoftwareSourceCode");
  assert.equal(ld.url, "https://git-radar.com/repo/acme/tool/");
  assert.equal(ld.codeRepository, "https://github.com/acme/tool");
  assert.equal(ld.license, "https://spdx.org/licenses/MIT.html");
  assert.equal(ld.dateCreated, "2026-12-01");
  const text = JSON.stringify(ld);
  assert.ok(!text.includes("999") && !text.includes("aggregateRating") && !text.includes("interactionStatistic"));
});

test("a repo that has left GitHub is not linked as if it were still there", () => {
  assert.ok("codeRepository" in repoLd(site, { ...repo }));
  assert.ok(!("codeRepository" in repoLd(site, { ...repo, gone_since: "2026-12-26" })));
});

test("an unknown licence or language is left out, not guessed", () => {
  const ld = repoLd(site, { ...repo, license: "NOASSERTION", language: null });
  assert.equal(ld.license, undefined);
  assert.equal(ld.programmingLanguage, undefined);
});

test("a list keeps the page's order and links to our repo pages", () => {
  const ld = itemListLd(site, "Edition", "/edition/2026-12-22/", [{ ...repo }, { ...repo, owner: "b", name: "c", title: "c" }], "2026-12-22");
  const items = ld.itemListElement as { position: number; url: string }[];
  assert.deepEqual(items.map((i) => i.position), [1, 2]);
  assert.equal(items[1].url, "https://git-radar.com/repo/b/c/");
  assert.equal(ld.datePublished, "2026-12-22");
});

test("the site graph names the publisher", () => {
  const g = websiteLd(site)["@graph"];
  assert.deepEqual(g.map((n) => n["@type"]), ["WebSite", "Organization"]);
});

test("serialized JSON cannot close its script tag", () => {
  const out = serialize(repoLd(site, { ...repo, summary: "</script><script>alert(1)</script>" }));
  assert.ok(!out.includes("</script"));
  assert.deepEqual(JSON.parse(out).description, "</script><script>alert(1)</script>");
});
