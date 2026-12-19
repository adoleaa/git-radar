// Run with: node --experimental-strip-types --test lib/explore.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { exploreLinks, packageLink } from "./explore.ts";

const href = (cmd: string) => packageLink(cmd)?.href ?? null;

test("the install commands actually on the site today", () => {
  // Real values from data/entries, including the awkward ones.
  assert.equal(href("npx skills add wheresryan22/anatomy -g"), "https://www.npmjs.com/package/skills");
  assert.equal(href("npx @deepseek-ai/dsh web"), "https://www.npmjs.com/package/@deepseek-ai/dsh");
  assert.equal(href("cargo install dotslash"), "https://crates.io/crates/dotslash");
  assert.equal(href("uv pip install -e '.[render]'"), null); // a local path, not a package
});

test("each supported package manager", () => {
  assert.equal(href("pip install rocket"), "https://pypi.org/project/rocket/");
  assert.equal(href("pip3 install rocket"), "https://pypi.org/project/rocket/");
  assert.equal(href("pipx install rocket"), "https://pypi.org/project/rocket/");
  assert.equal(href("uvx ruff"), "https://pypi.org/project/ruff/");
  assert.equal(href("uv tool install ruff"), "https://pypi.org/project/ruff/");
  assert.equal(href("npm i left-pad"), "https://www.npmjs.com/package/left-pad");
  assert.equal(href("npm install left-pad"), "https://www.npmjs.com/package/left-pad");
  assert.equal(href("pnpm add left-pad"), "https://www.npmjs.com/package/left-pad");
  assert.equal(href("yarn add left-pad"), "https://www.npmjs.com/package/left-pad");
  assert.equal(href("bunx cowsay"), "https://www.npmjs.com/package/cowsay");
  assert.equal(href("cargo add serde"), "https://crates.io/crates/serde");
  assert.equal(href("gem install rails"), "https://rubygems.org/gems/rails");
  assert.equal(href("brew install ripgrep"), "https://formulae.brew.sh/formula/ripgrep");
  assert.equal(href("composer require monolog/monolog"), "https://packagist.org/packages/monolog/monolog");
  assert.equal(href("ollama run qwen3"), "https://ollama.com/library/qwen3");
  assert.equal(href("go install github.com/x/y/cmd/z@latest"), "https://pkg.go.dev/github.com/x/y/cmd/z");
});

test("version and extra specifiers are stripped, scopes are kept", () => {
  assert.equal(href("pip install rocket==2.1"), "https://pypi.org/project/rocket/");
  assert.equal(href("pip install 'rocket[all]'"), null); // quoted, so left alone
  assert.equal(href("pip install rocket[all]"), "https://pypi.org/project/rocket/");
  assert.equal(href("npm i left-pad@1.3.0"), "https://www.npmjs.com/package/left-pad");
  assert.equal(href("npm i @scope/pkg@2"), "https://www.npmjs.com/package/@scope/pkg");
});

test("anything we cannot resolve gives no link rather than a wrong one", () => {
  for (const cmd of [
    "",
    "   ",
    "git clone https://github.com/a/b",
    "docker run -p 80:80 acme/x", // flags with values are too easy to misread
    "apt install nginx", // no canonical public page
    "pip install ./local-dir",
    "pip install ~/thing",
    "pip install $PKG",
    "npm i", // no package named
    "npm i --global", // only flags
    "composer require monolog", // packagist needs vendor/package
    "cargo install a/b", // slashes are not crate names
  ]) {
    assert.equal(href(cmd), null, `expected no link for: ${cmd}`);
  }
});

test("every repo gets the four services, and the registry page only when derivable", () => {
  const base = exploreLinks("acme/rocket");
  assert.deepEqual(base.map((l) => l.label), ["Open for AI", "Architecture", "Full star history", "Security score"]);
  assert.ok(base.every((l) => l.href.startsWith("https://") && l.note.length > 10));
  assert.ok(base[0].href.endsWith("/acme/rocket"));
  assert.ok(base[3].href.endsWith("uri=github.com/acme/rocket"));

  assert.equal(exploreLinks("acme/rocket", "pip install rocket").length, 5);
  assert.equal(exploreLinks("acme/rocket", "git clone x").length, 4);
});
