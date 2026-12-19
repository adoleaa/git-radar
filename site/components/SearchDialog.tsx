"use client";

import { useEffect, useMemo, useRef, useState } from "react";

type Item = { id: string; owner: string; name: string; title: string; summary: string; language: string | null; tags: string[] };

export default function SearchDialog() {
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [items, setItems] = useState<Item[] | null>(null);
  const [sel, setSel] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      } else if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!open) return;
    setTimeout(() => input.current?.focus(), 0);
    if (!items) fetch("/search.json").then((r) => r.json()).then(setItems).catch(() => setItems([]));
  }, [open, items]);

  const results = useMemo(() => {
    if (!items) return [];
    const terms = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!terms.length) return items.slice(0, 8);
    return items
      .map((it) => {
        const hay = `${it.title} ${it.id} ${it.summary} ${it.language || ""} ${it.tags.join(" ")}`.toLowerCase();
        const score = terms.reduce((s, t) => s + (hay.includes(t) ? (it.title.toLowerCase().includes(t) || it.id.toLowerCase().includes(t) ? 3 : 1) : -100), 0);
        return { it, score };
      })
      .filter((r) => r.score > 0)
      .sort((a, b) => b.score - a.score)
      .slice(0, 12)
      .map((r) => r.it);
  }, [q, items]);

  const go = (it: Item) => (window.location.href = `/repo/${it.owner}/${it.name}/`);

  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className="flex items-center gap-2 rounded-md border border-line px-2.5 py-1.5 text-sm text-muted hover:text-ink">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
        <span className="hidden sm:inline">Search</span>
        <kbd className="hidden rounded border border-line px-1 font-mono text-[10px] sm:inline">⌘K</kbd>
      </button>
      {open && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 p-4 pt-[12vh]" onClick={() => setOpen(false)}>
          <div role="dialog" aria-modal="true" aria-label="Search projects" className="w-full max-w-xl overflow-hidden rounded-xl border border-line bg-paper shadow-2xl" onClick={(e) => e.stopPropagation()}>
            <input
              ref={input}
              value={q}
              onChange={(e) => { setQ(e.target.value); setSel(0); }}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown") { e.preventDefault(); setSel((s) => Math.min(s + 1, results.length - 1)); }
                if (e.key === "ArrowUp") { e.preventDefault(); setSel((s) => Math.max(s - 1, 0)); }
                if (e.key === "Enter" && results[sel]) go(results[sel]);
              }}
              placeholder="Search projects, languages, tags…"
              aria-label="Search"
              className="w-full border-b border-line bg-transparent px-4 py-3 text-base outline-none"
            />
            <ul className="max-h-[50vh] overflow-y-auto p-2">
              {items === null && <li className="px-3 py-2 text-sm text-muted">Loading…</li>}
              {items && results.length === 0 && <li className="px-3 py-2 text-sm text-muted">No matches.</li>}
              {results.map((it, i) => (
                <li key={it.id}>
                  <button type="button" onMouseEnter={() => setSel(i)} onClick={() => go(it)} className={`w-full rounded-lg px-3 py-2 text-left ${i === sel ? "bg-accent-soft" : ""}`}>
                    <div className="text-sm font-medium">{it.title} <span className="font-mono text-xs text-muted">{it.id}</span></div>
                    <div className="line-clamp-1 text-xs text-muted">{it.summary}</div>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </>
  );
}
