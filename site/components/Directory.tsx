"use client";

import { useMemo, useState } from "react";
import type { CardData, Category } from "@/lib/data";
import { monthLabel } from "@/lib/format";
import RepoCard from "./RepoCard";

type Facet = { key: string; label: string; count: number };

function Chips({ title, options, value, onChange }: { title: string; options: Facet[]; value: string; onChange: (v: string) => void }) {
  if (options.length < 2) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="mr-1 font-mono text-[11px] uppercase tracking-wider text-muted">{title}</span>
      {options.map((o) => (
        <button
          key={o.key}
          onClick={() => onChange(value === o.key ? "" : o.key)}
          aria-pressed={value === o.key}
          className={`rounded-full border px-2.5 py-1 text-xs transition ${
            value === o.key ? "border-accent bg-accent text-paper" : "border-line text-muted hover:border-accent hover:text-ink"
          }`}
        >
          {o.label} <span className="font-mono opacity-70">{o.count}</span>
        </button>
      ))}
    </div>
  );
}

const SORTS = [
  { key: "stars", label: "Most stars", fn: (a: CardData, b: CardData) => b.stars - a.stars },
  { key: "newest", label: "Newest launch", fn: (a: CardData, b: CardData) => (b.created_at || "").localeCompare(a.created_at || "") },
  { key: "oldest", label: "Earliest launch", fn: (a: CardData, b: CardData) => (a.created_at || "").localeCompare(b.created_at || "") },
  { key: "rising", label: "Rising now", fn: (a: CardData, b: CardData) => b.stars_7d - a.stars_7d },
] as const;

export default function Directory({ items, categories, pageSize = 25 }: { items: CardData[]; categories: Category[]; pageSize?: number }) {
  const [cat, setCat] = useState("");
  const [lang, setLang] = useState("");
  const [month, setMonth] = useState("");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<(typeof SORTS)[number]["key"]>("stars");
  const [shown, setShown] = useState(pageSize);

  const facets = useMemo(() => {
    const count = (pick: (e: CardData) => string | null | undefined) => {
      const m = new Map<string, number>();
      for (const e of items) {
        const k = pick(e);
        if (k) m.set(k, (m.get(k) || 0) + 1);
      }
      return m;
    };
    const cats = count((e) => e.category);
    const langs = count((e) => e.language);
    const months = count((e) => e.launch_month);
    return {
      cats: categories.filter((c) => cats.get(c.slug)).map((c) => ({ key: c.slug, label: c.name, count: cats.get(c.slug)! })),
      langs: [...langs.entries()].sort((a, b) => b[1] - a[1]).slice(0, 12).map(([key, count]) => ({ key, label: key, count })),
      months: [...months.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([key, count]) => ({ key, label: monthLabel(key), count })),
    };
  }, [items, categories]);

  const list = useMemo(() => {
    const q = query.trim().toLowerCase();
    const out = items.filter(
      (e) =>
        (!cat || e.category === cat) &&
        (!lang || e.language === lang) &&
        (!month || e.launch_month === month) &&
        (!q || `${e.id} ${e.title} ${e.summary} ${e.tags.join(" ")}`.toLowerCase().includes(q)),
    );
    return out.sort(SORTS.find((s) => s.key === sort)!.fn);
  }, [items, cat, lang, month, query, sort]);

  const filtered = cat || lang || month || query.trim();

  return (
    <div className="space-y-5">
      <div className="space-y-2.5 rounded-xl border border-line bg-card p-4">
        <Chips title="Category" options={facets.cats} value={cat} onChange={(v) => { setCat(v); setShown(pageSize); }} />
        <Chips title="Language" options={facets.langs} value={lang} onChange={(v) => { setLang(v); setShown(pageSize); }} />
        <Chips title="Launched" options={facets.months} value={month} onChange={(v) => { setMonth(v); setShown(pageSize); }} />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <input
            value={query}
            onChange={(e) => { setQuery(e.target.value); setShown(pageSize); }}
            placeholder="Filter by name or keyword"
            aria-label="Filter the directory"
            className="w-56 rounded-lg border border-line bg-paper px-3 py-1.5 text-sm outline-none focus:border-accent"
          />
          <p className="font-mono text-xs text-muted">
            {list.length} {list.length === 1 ? "project" : "projects"}
            {filtered && (
              <button onClick={() => { setCat(""); setLang(""); setMonth(""); setQuery(""); }} className="ml-2 text-accent hover:underline">
                clear
              </button>
            )}
          </p>
        </div>
        <div role="tablist" aria-label="Sort" className="flex flex-wrap rounded-lg border border-line p-0.5 text-sm">
          {SORTS.map((s) => (
            <button
              key={s.key}
              role="tab"
              aria-selected={sort === s.key}
              onClick={() => setSort(s.key)}
              className={`rounded-md px-3 py-1 ${sort === s.key ? "bg-accent text-paper" : "text-muted hover:text-ink"}`}
            >
              {s.label}
            </button>
          ))}
        </div>
      </div>

      {list.length === 0 ? (
        <p className="rounded-xl border border-line bg-card px-4 py-8 text-center text-sm text-muted">
          Nothing matches those filters yet.
        </p>
      ) : (
        <ol className="grid gap-3">
          {list.slice(0, shown).map((e, i) => (
            <li key={e.id} className="flex items-start gap-3">
              <span className="mt-4 w-7 shrink-0 text-right font-mono text-xs text-muted">{sort === "stars" && !filtered ? i + 1 : ""}</span>
              <div className="min-w-0 flex-1">
                <RepoCard e={e} />
              </div>
            </li>
          ))}
        </ol>
      )}

      {shown < list.length && (
        <button onClick={() => setShown((n) => n + pageSize)} className="w-full rounded-lg border border-line py-2 text-sm text-muted hover:text-ink">
          Show more ({list.length - shown} left)
        </button>
      )}
    </div>
  );
}
