"use client";

import { useEffect, useState } from "react";
import { readSaved } from "@/components/Actions";
import RepoCard from "@/components/RepoCard";
import type { CardData } from "@/lib/data";

export default function SavedList() {
  const [items, setItems] = useState<CardData[] | null>(null);
  useEffect(() => {
    const load = () =>
      fetch("/search.json")
        .then((r) => r.json())
        .then((all: CardData[]) => {
          const ids = readSaved();
          setItems(ids.map((id) => all.find((e) => e.id === id)).filter(Boolean) as CardData[]);
        })
        .catch(() => setItems([]));
    load();
    window.addEventListener("git-radar:saved", load);
    return () => window.removeEventListener("git-radar:saved", load);
  }, []);
  if (items === null) return <p className="text-sm text-muted">Loading…</p>;
  if (!items.length) return <p className="text-sm text-muted">Nothing saved yet. Use the Save button on any project.</p>;
  return <div className="grid gap-3">{items.map((e) => <RepoCard key={e.id} e={e} />)}</div>;
}
