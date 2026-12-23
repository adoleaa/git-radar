import assert from "node:assert/strict";
import { test } from "node:test";
import { webUrl } from "./links.ts";

test("a homepage saved without a scheme becomes an absolute link", () => {
  assert.equal(webUrl("learnharness.ai"), "https://learnharness.ai/");
  assert.equal(webUrl("www.aoci.ai"), "https://www.aoci.ai/");
  assert.equal(webUrl("//example.com/docs"), "https://example.com/docs");
  assert.equal(webUrl("example.com:8080/x"), "https://example.com:8080/x");
});

test("a full link is left as it was", () => {
  assert.equal(webUrl("https://example.com"), "https://example.com");
  assert.equal(webUrl("http://example.com/a?b=c"), "http://example.com/a?b=c");
});

test("anything that is not a web link gives no button", () => {
  for (const s of ["", "  ", null, undefined, "n/a", "coming soon", "javascript:alert(1)", "mailto:a@b.co"]) assert.equal(webUrl(s), "");
});
