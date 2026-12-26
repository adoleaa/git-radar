import fs from "node:fs";
import { activePromotions, brokenPromotions, type Placement, type Promotion as Promo } from "./promoted";
import path from "node:path";
import { webUrl } from "./links";
import type { MetricRow } from "./metrics";

const ROOT = path.join(process.cwd(), "..");
const DATA = path.join(ROOT, "data");

export type Entry = {
  id: string;
  url: string;
  owner: string;
  name: string;
  owner_avatar?: string;
  title: string;
  description: string;
  summary: string;
  why_trending: string;
  highlights: string[];
  category: string;
  tags: string[];
  language: string | null;
  license: string | null;
  topics: string[];
  homepage: string;
  install_command: string;
  alternatives: string[];
  stars: number;
  stars_7d: number;
  forks: number;
  created_at: string;
  pushed_at: string;
  sources: string[];
  discussions: { source: string; title: string; url: string }[];
  score: number;
  first_seen: string;
  last_updated: string;
  /** The day the pipeline first found the repository missing from GitHub. Absent while it is there. */
  gone_since?: string;
  written_by?: { editor: string; checker: string };
  kind?: "daily" | "directory";
  launch_month?: string;
  stars_history: { date: string; stars: number }[];
};

export type Category = { slug: string; name: string; blurb: string };
export type Collection = { slug: string; name: string; match_tags?: string[]; match_languages?: string[]; max_age_days?: number };
/** cta marks the "your logo here" invitation slot; house marks one of our own, which is still
 *  labelled and rel="sponsored" so a link between sites we own is never taken for a paid link. */
export type Sponsor = { name: string; blurb: string; url: string; logo?: string; mark?: string; cta?: boolean };
export type SiteConfig = {
  name: string;
  tagline: string;
  url: string;
  owner: string;
  contact_email: string;
  newsletter_signup_url: string;
  suggest_repo_url: string;
  sponsors: Sponsor[];
};
export type { Promotion } from "./promoted";

export type Issue = { date: string; kind: string; subject: string; body: string; ids: string[] };

function readJson<T>(file: string, fallback: T): T {
  try {
    return JSON.parse(fs.readFileSync(file, "utf8")) as T;
  } catch {
    return fallback;
  }
}

/**
 * The config is read strictly: a typo must fail the build loudly, so Cloudflare keeps the
 * last good deploy live instead of publishing a site with no name and no categories.
 * Data files are different and may legitimately be missing, so those still fall back.
 */
function readConfig() {
  const file = path.join(ROOT, "config", "radar.json");
  let raw: string;
  try {
    raw = fs.readFileSync(file, "utf8");
  } catch {
    throw new Error(`config/radar.json could not be read at ${file}`);
  }
  try {
    return JSON.parse(raw) as { site: SiteConfig; categories: Category[]; collections: Collection[]; promoted?: Promo[] };
  } catch (e) {
    throw new Error(
      `config/radar.json is not valid JSON: ${(e as Error).message}. ` +
        "A stray or missing comma is the usual cause. Nothing was published; the previous site is still live.",
    );
  }
}

const config = readConfig();

/** What the pipeline read from GitHub for a placed repository. */
export type PromotedRepo = {
  id: string;
  url?: string;
  description?: string;
  language?: string | null;
  license?: string | null;
  stars?: number;
  owner_avatar?: string;
  created_at?: string;
  refreshed?: string;
  /** Set when the repo may not hold a paid slot, or has gone away. */
  blocked?: string | null;
};

export type PlacedRepo = { promo: Promo; repo: PromotedRepo };

function promotedData(): Record<string, PromotedRepo> {
  return readJson<Record<string, PromotedRepo>>(path.join(DATA, "promoted.json"), {});
}

/** Paid placements for a given day, joined to live GitHub data.
 *
 *  A placement only renders once the pipeline has fetched its repository and cleared it,
 *  so a slot shows real numbers or nothing at all. The build date decides the window: the
 *  site rebuilds at least every six hours, so a campaign ends within that of its last day. */
export function promotions(placement: Placement, day?: string): PlacedRepo[] {
  const today = day || new Date().toISOString().slice(0, 10);
  const data = promotedData();
  return activePromotions(config.promoted || [], today, placement)
    .map((promo) => ({ promo, repo: data[promo.repo] }))
    .filter((x): x is PlacedRepo => Boolean(x.repo) && !x.repo.blocked);
}

/** Everything wrong with the configured placements, in words, for the status page. */
export function promotionProblems(day?: string): string[] {
  const today = day || new Date().toISOString().slice(0, 10);
  const data = promotedData();
  const out = brokenPromotions(config.promoted || []).map(({ promo, why }) => `${promo?.sponsor || "a placement"}: ${why}`);
  for (const p of config.promoted || []) {
    if (brokenPromotions([p]).length) continue;
    if (p.ends < today || p.starts > today) continue;
    const repo = data[p.repo];
    if (!repo) out.push(`${p.sponsor}: ${p.repo} has no GitHub data yet, so the slot is empty until the next data run`);
    else if (repo.blocked) out.push(`${p.sponsor}: ${p.repo} is not allowed in a paid slot, ${repo.blocked}`);
  }
  return out;
}

export const site = config.site;
export const categories = config.categories;
export const collections = config.collections;

let cache: Entry[] | null = null;
export function entries(): Entry[] {
  if (cache) return cache;
  const dir = path.join(DATA, "entries");
  const files = fs.existsSync(dir) ? fs.readdirSync(dir).filter((f) => f.endsWith(".json")) : [];
  cache = files.map((f) => readJson<Entry>(path.join(dir, f), null as unknown as Entry)).filter(Boolean);
  for (const e of cache) e.homepage = webUrl(e.homepage);
  cache.sort((a, b) => b.score - a.score);
  return cache;
}

/** What the daily radar found. The directory back catalogue is kept separate. */
export function dailyEntries(): Entry[] {
  return entries().filter((e) => e.kind !== "directory");
}

/** The directory of projects launched inside the window, ranked by stars gained since launch. */
export function directoryEntries(): Entry[] {
  return entries()
    .filter((e) => e.kind === "directory")
    .sort((a, b) => b.stars - a.stars);
}

export function launchMonths(): { month: string; count: number }[] {
  const m = new Map<string, number>();
  for (const e of directoryEntries()) if (e.launch_month) m.set(e.launch_month, (m.get(e.launch_month) || 0) + 1);
  return [...m.entries()].map(([month, count]) => ({ month, count })).sort((a, b) => b.month.localeCompare(a.month));
}

export function entry(owner: string, name: string): Entry | undefined {
  return entries().find((e) => e.owner === owner && e.name === name);
}

export function days(): { date: string; ids: string[] }[] {
  const dir = path.join(DATA, "days");
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((f) => f.endsWith(".json"))
    .map((f) => ({ date: f.replace(".json", ""), ids: readJson<string[]>(path.join(dir, f), []) }))
    .sort((a, b) => b.date.localeCompare(a.date));
}

/** Days with at least one entry still on the site, newest first: the dated edition pages. */
export function editions(): { date: string; items: Entry[] }[] {
  const byId = new Map(entries().map((e) => [e.id, e]));
  return days()
    .map((d) => ({ date: d.date, items: d.ids.map((id) => byId.get(id)).filter((e): e is Entry => !!e) }))
    .filter((d) => /^\d{4}-\d{2}-\d{2}$/.test(d.date) && d.items.length > 0);
}

export function issues(): Issue[] {
  const dir = path.join(DATA, "newsletter", "issues");
  if (!fs.existsSync(dir)) return [];
  return fs
    .readdirSync(dir)
    .filter((f) => f.endsWith(".json"))
    .map((f) => ({ ...readJson<Issue>(path.join(dir, f), {} as Issue), slug: f.replace(".json", "") }))
    .sort((a, b) => b.date.localeCompare(a.date)) as (Issue & { slug: string })[];
}

export function metricRows(): MetricRow[] {
  return readJson<MetricRow[]>(path.join(DATA, "metrics", "daily.json"), []);
}

export type SocialLedger = {
  date: string;
  mode?: string;
  review?: { issue?: number; approved?: boolean; skipped?: boolean };
  platforms?: Record<string, { status?: string }>;
  warnings?: string[];
};

/** The newest day's social thread record (data/social/<date>.json), if any. */
export function latestSocial(): SocialLedger | null {
  const dir = path.join(DATA, "social");
  if (!fs.existsSync(dir)) return null;
  const last = fs.readdirSync(dir).filter((f) => /^\d{4}-\d{2}-\d{2}\.json$/.test(f)).sort().at(-1);
  return last ? readJson<SocialLedger | null>(path.join(dir, last), null) : null;
}

export function health(): Record<string, unknown> {
  return readJson(path.join(DATA, "health", "latest.json"), {});
}

export const slug = (s: string) => s.toLowerCase().replace(/\+/g, "plus").replace(/#/g, "sharp").replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");

export function languages(): { name: string; slug: string; count: number }[] {
  const m = new Map<string, number>();
  for (const e of entries()) if (e.language) m.set(e.language, (m.get(e.language) || 0) + 1);
  return [...m.entries()].map(([name, count]) => ({ name, slug: slug(name), count })).sort((a, b) => b.count - a.count);
}

export function inCollection(c: Collection, e: Entry, today: string): boolean {
  if (c.match_tags && e.tags.concat(e.topics).some((t) => c.match_tags!.includes(t))) return true;
  if (c.match_languages && e.language && c.match_languages.includes(e.language)) return true;
  if (c.max_age_days != null && e.created_at) {
    const age = (Date.parse(today) - Date.parse(e.created_at)) / 86400000;
    if (age <= c.max_age_days) return true;
  }
  return false;
}

export function latestDate(): string {
  return days()[0]?.date || new Date().toISOString().slice(0, 10);
}

export function fmt(n: number): string {
  if (n >= 1000000) return (n / 1000000).toFixed(1).replace(/\.0$/, "") + "M";
  if (n >= 1000) return (n / 1000).toFixed(1).replace(/\.0$/, "") + "k";
  return String(n);
}

export const SOURCE_LABEL: Record<string, string> = {
  "github-trending": "GitHub Trending",
  "github-search": "New on GitHub",
  hackernews: "Hacker News",
  reddit: "Reddit",
  suggestion: "Reader suggestion",
  "github-backfill": "Directory scan of the last 6 months",
};

/** Small card payload for client components (sorting, search, saved). */
export function cardData(e: Entry) {
  return {
    id: e.id,
    owner: e.owner,
    name: e.name,
    title: e.title,
    summary: e.summary,
    category: e.category,
    language: e.language,
    license: e.license,
    stars: e.stars,
    stars_7d: e.stars_7d,
    score: e.score,
    first_seen: e.first_seen,
    created_at: e.created_at,
    sources: e.sources,
    install_command: e.install_command,
    url: e.url,
    spark: e.stars_history.map((h) => h.stars),
    tags: e.tags,
    kind: e.kind ?? "daily",
    launch_month: e.launch_month ?? "",
    gone: Boolean(e.gone_since),
  };
}
export type CardData = ReturnType<typeof cardData>;
