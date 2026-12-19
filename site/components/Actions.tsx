"use client";

import { useEffect, useState } from "react";

const KEY = "git-radar:saved";

export function readSaved(): string[] {
  try {
    return JSON.parse(localStorage.getItem(KEY) || "[]");
  } catch {
    return [];
  }
}

function writeSaved(ids: string[]) {
  try {
    localStorage.setItem(KEY, JSON.stringify(ids));
    window.dispatchEvent(new Event("git-radar:saved"));
  } catch {
    /* storage blocked */
  }
}

const btn = "inline-flex items-center gap-1 rounded-md border border-line px-2 py-1 text-xs font-medium text-muted hover:border-accent hover:text-ink";

export function SaveButton({ id }: { id: string }) {
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    const sync = () => setSaved(readSaved().includes(id));
    sync();
    window.addEventListener("git-radar:saved", sync);
    return () => window.removeEventListener("git-radar:saved", sync);
  }, [id]);
  return (
    <button
      type="button"
      className={btn + (saved ? " border-accent text-accent" : "")}
      aria-pressed={saved}
      onClick={() => {
        const cur = readSaved();
        writeSaved(saved ? cur.filter((x) => x !== id) : [id, ...cur]);
      }}
    >
      {saved ? "Saved" : "Save"}
    </button>
  );
}

export function ShareButton({ path, title }: { path: string; title: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className={btn}
      onClick={async () => {
        const url = new URL(path, window.location.origin).toString();
        try {
          if (navigator.share) await navigator.share({ title, url });
          else {
            await navigator.clipboard.writeText(url);
            setDone(true);
            setTimeout(() => setDone(false), 1500);
          }
        } catch {
          /* cancelled */
        }
      }}
    >
      {done ? "Link copied" : "Share"}
    </button>
  );
}

export function CopyButton({ text, label = "Copy install" }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className={btn}
      title={text}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setDone(true);
          setTimeout(() => setDone(false), 1500);
        } catch {
          /* blocked */
        }
      }}
    >
      {done ? "Copied" : label}
    </button>
  );
}
