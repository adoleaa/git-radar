"use client";

import { useEffect, useState } from "react";
import type { Sponsor } from "@/lib/data";
import { initials } from "@/lib/sponsors";

const KEY = "git-radar:sponsors-hidden";

function Item({ s }: { s: Sponsor }) {
  const external = !s.url.startsWith("/");
  return (
    <a
      href={s.url}
      className="flex shrink-0 items-center gap-2 hover:text-ink"
      rel={external ? "sponsored noopener" : undefined}
      target={external ? "_blank" : undefined}
    >
      {s.cta ? (
        <span className="grid h-5 w-5 shrink-0 place-items-center rounded border border-dashed border-muted/70 text-[11px] leading-none text-muted">
          +
        </span>
      ) : s.logo ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={s.logo} alt="" aria-hidden className="h-5 w-5 shrink-0 rounded object-cover" />
      ) : (
        <span className="grid h-5 w-5 shrink-0 place-items-center rounded bg-ink/10 font-mono text-[10px] font-bold leading-none text-ink">
          {s.mark || initials(s.name)}
        </span>
      )}
      <span className="whitespace-nowrap">
        <strong className="font-semibold text-ink">{s.name}</strong>
        {s.blurb ? <span className="text-muted">: {s.blurb}</span> : null}
      </span>
    </a>
  );
}

/**
 * The sponsor strip, pinned to the bottom and dismissible.
 *
 * It scrolls so several sponsors share one line without stacking, and it can be closed,
 * because an advertisement a reader cannot get rid of is the thing that makes people
 * install blockers. Dismissal is remembered per browser; it is only a convenience, so a
 * browser that refuses storage simply shows the strip again next time.
 */
export default function SponsorTicker({ sponsors }: { sponsors: Sponsor[] }) {
  const [hidden, setHidden] = useState(false);

  useEffect(() => {
    try {
      if (localStorage.getItem(KEY) === "1") setHidden(true);
    } catch {
      /* storage is off: show the strip */
    }
  }, []);

  if (hidden || !sponsors.length) return null;

  // One or two sponsors fit on the line already, and a short list scrolling past a mostly
  // empty strip just looks broken. Scrolling starts once there is something to scroll.
  const scroll = sponsors.length >= 3;
  const seconds = Math.max(30, sponsors.length * 11);

  return (
    <aside
      aria-label="Sponsors"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-card/95 backdrop-blur"
    >
      <div className="flex items-center">
        <div className="ticker-strip relative min-w-0 flex-1 overflow-hidden py-2.5 text-xs text-muted">
          <div
            className={`flex gap-10 pl-4 ${scroll ? "ticker-track w-max" : "flex-wrap"}`}
            style={scroll ? { animationDuration: `${seconds}s` } : undefined}
          >
            {sponsors.map((s) => (
              <Item key={s.name} s={s} />
            ))}
            {scroll && (
              <span className="flex shrink-0 gap-10" aria-hidden>
                {sponsors.map((s) => (
                  <Item key={`${s.name}-again`} s={s} />
                ))}
              </span>
            )}
          </div>
        </div>
        <button
          type="button"
          onClick={() => {
            setHidden(true);
            try {
              localStorage.setItem(KEY, "1");
            } catch {
              /* nothing to remember it with */
            }
          }}
          className="shrink-0 px-4 py-2.5 text-muted hover:text-ink"
          aria-label="Hide the sponsor strip"
        >
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.6">
            <path d="M2 2l10 10M12 2L2 12" strokeLinecap="round" />
          </svg>
        </button>
      </div>
    </aside>
  );
}
