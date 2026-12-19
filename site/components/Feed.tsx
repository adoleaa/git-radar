"use client";

import { useState } from "react";
import type { CardData } from "@/lib/data";
import RepoCard from "./RepoCard";

const SORTS = [
  { key: "trending", label: "Trending", fn: (a: CardData, b: CardData) => b.score - a.score },
  { key: "rising", label: "Rising", fn: (a: CardData, b: CardData) => b.stars_7d - a.stars_7d },
  { key: "new", label: "New", fn: (a: CardData, b: CardData) => b.first_seen.localeCompare(a.first_seen) || b.score - a.score },
  { key: "top", label: "Top", fn: (a: CardData, b: CardData) => b.stars - a.stars },
] as const;

export default function Feed({ items, title, updated, sources, pageSize = 30 }: { items: CardData[]; title: string; updated?: string; sources?: string; pageSize?: number }) {
  const [sort, setSort] = useState<(typeof SORTS)[number]["key"]>("trending");
  const [shown, setShown] = useState(pageSize);
  const list = [...items].sort(SORTS.find((s) => s.key === sort)!.fn);
  return (
    <section>
      <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">{title} <span className="font-mono text-sm font-normal text-muted">{items.length}</span></h2>
          {(updated || sources) && <p className="text-xs text-muted">{[updated && `Updated ${updated}`, sources].filter(Boolean).join(" · ")}</p>}
        </div>
        <div role="tablist" aria-label="Sort" className="flex rounded-lg border border-line p-0.5 text-sm">
          {SORTS.map((s) => (
            <button key={s.key} role="tab" aria-selected={sort === s.key} onClick={() => setSort(s.key)} className={`rounded-md px-3 py-1 ${sort === s.key ? "bg-accent text-paper" : "text-muted hover:text-ink"}`}>
              {s.label}
            </button>
          ))}
        </div>
      </div>
      <div className="grid gap-3">
        {list.slice(0, shown).map((e) => <RepoCard key={e.id} e={e} />)}
      </div>
      {shown < list.length && (
        <button onClick={() => setShown((n) => n + pageSize)} className="mt-4 w-full rounded-lg border border-line py-2 text-sm text-muted hover:text-ink">
          Show more ({list.length - shown} left)
        </button>
      )}
    </section>
  );
}
