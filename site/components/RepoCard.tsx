import Link from "next/link";
import type { CardData } from "@/lib/data";
import { fmt, monthLabel } from "@/lib/format";
import LangBadge from "./LangBadge";
import Sparkline from "./Sparkline";
import { CopyButton, SaveButton, ShareButton } from "./Actions";
import { AI_LINK } from "@/lib/explore";

const SOURCE_SHORT: Record<string, string> = {
  "github-trending": "Trending",
  "github-search": "New",
  hackernews: "HN",
  reddit: "Reddit",
  suggestion: "Suggested",
  "github-backfill": "Directory",
};

export default function RepoCard({ e }: { e: CardData }) {
  const href = `/repo/${e.owner}/${e.name}/`;
  return (
    <article className="flex gap-3 rounded-xl border border-line bg-card p-4 transition hover:border-accent/60">
      <LangBadge language={e.language} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
          <h3 className="min-w-0 text-[15px] font-semibold leading-snug">
            <Link href={href} className="hover:underline">
              {e.title}
            </Link>
            <span className="ml-2 font-mono text-xs font-normal text-muted">{e.id}</span>
          </h3>
          <div className="flex items-center gap-2 font-mono text-xs text-muted">
            <Sparkline points={e.spark} label={`Star trend for ${e.id}`} />
            <span title="Stars">★ {fmt(e.stars)}</span>
            {e.stars_7d > 0 && <span className="text-accent" title="Stars gained in the last 7 days">+{fmt(e.stars_7d)}</span>}
          </div>
        </div>
        <p className="mt-1 text-sm leading-relaxed text-ink/85">{e.summary}</p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="font-mono text-[11px] text-muted">
            {[
              e.gone ? "No longer on GitHub" : null,
              e.language,
              e.license && e.license !== "NOASSERTION" ? e.license : null,
              e.kind === "directory" && e.launch_month ? `Launched ${monthLabel(e.launch_month)}` : null,
              ...(e.kind === "directory" ? [] : e.sources.map((s) => SOURCE_SHORT[s] || s)),
            ].filter(Boolean).join(" · ")}
          </span>
          <span className="ml-auto flex flex-wrap gap-1.5">
            {!e.gone && (<>
            <a className="inline-flex items-center rounded-md border border-line px-2 py-1 text-xs font-medium text-muted hover:border-accent hover:text-ink" href={e.url} target="_blank" rel="noopener noreferrer">
              View repo
            </a>
            {e.install_command && <CopyButton text={e.install_command} />}
            <a
              className="inline-flex items-center rounded-md border border-line px-2 py-1 text-xs font-medium text-muted hover:border-accent hover:text-ink"
              href={AI_LINK(e.id)}
              target="_blank"
              rel="noopener noreferrer"
              title="Open the whole repo as prompt-ready text on gitingest.com"
            >
              For AI
            </a>
            </>)}
            <ShareButton path={href} title={e.title} />
            <SaveButton id={e.id} />
          </span>
        </div>
      </div>
    </article>
  );
}
