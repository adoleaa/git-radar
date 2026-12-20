import type { Promotion } from "@/lib/promoted";

/**
 * A paid placement at the top of the feed. It says "Sponsored" in plain words and links
 * out with rel="sponsored", because a directory people trust is the only thing worth
 * advertising on, and search engines require paid links to be marked.
 */
export default function PromotedCard({ p }: { p: Promotion }) {
  return (
    <article className="rounded-xl border border-accent/50 bg-accent-soft p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h3 className="text-[15px] font-semibold leading-snug">
          <a href={p.url} target="_blank" rel="sponsored noopener noreferrer" className="hover:underline">
            {p.title}
          </a>
          {p.repo && <span className="ml-2 font-mono text-xs font-normal text-muted">{p.repo}</span>}
        </h3>
        <span className="rounded-md border border-accent/50 px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider text-accent">
          {p.house ? "Promoted" : "Sponsored"}
        </span>
      </div>
      <p className="mt-1 text-sm leading-relaxed text-ink/85">{p.summary}</p>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <span className="font-mono text-[11px] text-muted">
          {p.house ? `From ${p.sponsor}` : `Paid placement by ${p.sponsor}`}
        </span>
        <span className="ml-auto flex gap-1.5">
          {p.repo && (
            <a
              className="inline-flex items-center rounded-md border border-line px-2 py-1 text-xs font-medium text-muted hover:border-accent hover:text-ink"
              href={`https://github.com/${p.repo}`}
              target="_blank"
              rel="sponsored noopener noreferrer"
            >
              View repo
            </a>
          )}
          <a
            className="inline-flex items-center rounded-md border border-line px-2 py-1 text-xs font-medium text-muted hover:border-accent hover:text-ink"
            href={p.url}
            target="_blank"
            rel="sponsored noopener noreferrer"
          >
            Learn more
          </a>
        </span>
      </div>
    </article>
  );
}
