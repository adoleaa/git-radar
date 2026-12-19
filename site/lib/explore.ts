/**
 * Links that help a reader judge a repository without cloning it.
 *
 * Every one is a deterministic URL pattern, so there is no API call, nothing to build and
 * nothing that can break the site. They point at other people's services, so the UI says
 * where each one goes rather than passing them off as Git Radar features.
 */

export type ExploreLink = { label: string; href: string; note: string };

type Registry = { url: (name: string) => string; label: string; note: string };

const REGISTRIES: Record<string, Registry> = {
  pypi: { url: (n) => `https://pypi.org/project/${n}/`, label: "PyPI page", note: "Downloads and release history on pypi.org" },
  npm: { url: (n) => `https://www.npmjs.com/package/${n}`, label: "npm page", note: "Downloads and release history on npmjs.com" },
  crates: { url: (n) => `https://crates.io/crates/${n}`, label: "crates.io page", note: "Downloads and release history on crates.io" },
  rubygems: { url: (n) => `https://rubygems.org/gems/${n}`, label: "RubyGems page", note: "Downloads and release history on rubygems.org" },
  go: { url: (n) => `https://pkg.go.dev/${n}`, label: "pkg.go.dev page", note: "Package documentation on pkg.go.dev" },
  brew: { url: (n) => `https://formulae.brew.sh/formula/${n}`, label: "Homebrew formula", note: "Install counts on formulae.brew.sh" },
  packagist: { url: (n) => `https://packagist.org/packages/${n}`, label: "Packagist page", note: "Downloads and release history on packagist.org" },
  ollama: { url: (n) => `https://ollama.com/library/${n}`, label: "Ollama library", note: "Model sizes and tags on ollama.com" },
};

/** Command prefixes, longest first so "uv pip install" wins over "pip install". */
const PREFIXES: [string[], string][] = [
  [["uv", "pip", "install"], "pypi"],
  [["uv", "tool", "install"], "pypi"],
  [["pip", "install"], "pypi"],
  [["pip3", "install"], "pypi"],
  [["pipx", "install"], "pypi"],
  [["uvx"], "pypi"],
  [["npm", "install"], "npm"],
  [["npm", "i"], "npm"],
  [["npm", "add"], "npm"],
  [["pnpm", "add"], "npm"],
  [["pnpm", "install"], "npm"],
  [["yarn", "add"], "npm"],
  [["npx"], "npm"],
  [["bunx"], "npm"],
  [["cargo", "install"], "crates"],
  [["cargo", "add"], "crates"],
  [["gem", "install"], "rubygems"],
  [["go", "install"], "go"],
  [["brew", "install"], "brew"],
  [["composer", "require"], "packagist"],
  [["ollama", "run"], "ollama"],
  [["ollama", "pull"], "ollama"],
];

/** Strip a version suffix without eating the @ of an npm scope. */
function stripVersion(name: string): string {
  const at = name.startsWith("@") ? name.indexOf("@", 1) : name.indexOf("@");
  const base = at > 0 ? name.slice(0, at) : name;
  return base.split(/[[=<>~!;]/)[0];
}

/**
 * The registry page for an install command, or null when the command names a local path,
 * a package manager without a public page, or anything else we cannot resolve confidently.
 * Guessing wrong sends the reader to a 404, so this returns null whenever it is unsure.
 */
export function packageLink(command: string): ExploreLink | null {
  const parts = (command || "").trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return null;

  const hit = PREFIXES.find(([pre]) => pre.every((w, i) => parts[i] === w));
  if (!hit) return null;
  const [prefix, registry] = hit;

  const arg = parts.slice(prefix.length).find((t) => !t.startsWith("-"));
  if (!arg) return null;

  // A local path, a shell variable or a quoted argument is not a package name.
  if (/^[./~$'"]/.test(arg)) return null;
  const name = stripVersion(arg);
  if (!name || !/^@?[A-Za-z0-9][A-Za-z0-9._/-]*$/.test(name)) return null;
  // Slashes are only meaningful in Go paths, Packagist vendor/package, and npm scopes.
  const slashOk = registry === "go" || registry === "packagist" || (registry === "npm" && name.startsWith("@"));
  if (name.includes("/") && !slashOk) return null;
  if (registry === "packagist" && !name.includes("/")) return null;

  const r = REGISTRIES[registry];
  return { label: r.label, href: r.url(name), note: r.note };
}

/** The same four services for every repository, plus its registry page when there is one. */
export function exploreLinks(id: string, installCommand?: string): ExploreLink[] {
  const links: ExploreLink[] = [
    { label: "Open for AI", href: `https://gitingest.com/${id}`, note: "The whole repo as prompt-ready text on gitingest.com" },
    { label: "Architecture", href: `https://gitdiagram.com/${id}`, note: "An interactive diagram of the codebase on gitdiagram.com" },
    { label: "Full star history", href: `https://star-history.com/#${id}&Date`, note: "Stars since day one on star-history.com, which may ask you for a GitHub token" },
    { label: "Security score", href: `https://scorecard.dev/viewer/?uri=github.com/${id}`, note: "Supply-chain checks from the OpenSSF Scorecard project" },
  ];
  const pkg = installCommand ? packageLink(installCommand) : null;
  return pkg ? [...links, pkg] : links;
}

export const AI_LINK = (id: string) => `https://gitingest.com/${id}`;
