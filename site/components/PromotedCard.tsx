import type { PlacedRepo } from "@/lib/data";
import { fmt } from "@/lib/format";
import LangBadge from "./LangBadge";
import { AI_LINK } from "@/lib/explore";

/**
 * A sponsored repository.
 *
 * It is built from the same parts as an editorial card so a reader can compare like with
 * like, and labelled twice (a badge, and who paid) so nobody has to work out which it is.
 * The numbers come from GitHub, the one sentence comes from the sponsor, and the two are
 * kept visibly apart. Every outbound link carries rel="sponsored".
 */
export default function PromotedCard({ placed }: { placed: PlacedRepo }) {
  const { promo, repo } = placed;
  const name = promo.repo.split("/")[1];
  const target = promo.url || repo.url || `https://github.com/${promo.repo}`;
  const facts = [repo.language, repo.license && repo.license !== "NOASSERTION" ? repo.license : null]
    .filter(Boolean)
    .join(" · ");

  return (
    <article className="flex gap-3 rounded-xl border border-accent/40 bg-accent-soft/40 p-4">
      <LangBadge language={repo.language || null} />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
          <h3 className="min-w-0 text-[15px] font-semibold leading-snug">
            <a href={target} target="_blank" rel="sponsored noopener noreferrer" className="hover:underline">
              {name}
            </a>
            <span className="ml-2 font-mono text-xs font-normal text-muted">{promo.repo}</span>
          </h3>
          <div className="flex items-center gap-2 font-mono text-xs text-muted">
            <span className="rounded-md border border-accent/50 px-2 py-0.5 text-[10px] uppercase tracking-wider text-accent">
              Sponsored
            </span>
            <span title="Stars on GitHub">★ {fmt(repo.stars || 0)}</span>
          </div>
        </div>

        <p className="mt-1 text-sm leading-relaxed text-ink/85">{promo.pitch}</p>
        {repo.description && (
          <p className="mt-1 text-sm leading-relaxed text-muted">
            <span className="font-mono text-[11px] uppercase tracking-wider">On GitHub:</span> {repo.description}
          </p>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="font-mono text-[11px] text-muted">
            {[`Paid placement by ${promo.sponsor}`, facts].filter(Boolean).join(" · ")}
          </span>
          <span className="ml-auto flex flex-wrap gap-1.5">
            <a
              className="inline-flex items-center rounded-md border border-line px-2 py-1 text-xs font-medium text-muted hover:border-accent hover:text-ink"
              href={repo.url || `https://github.com/${promo.repo}`}
              target="_blank"
              rel="sponsored noopener noreferrer"
            >
              View repo
            </a>
            <a
              className="inline-flex items-center rounded-md border border-line px-2 py-1 text-xs font-medium text-muted hover:border-accent hover:text-ink"
              href={AI_LINK(promo.repo)}
              target="_blank"
              rel="sponsored noopener noreferrer"
              title="Open the whole repo as prompt-ready text on gitingest.com"
            >
              For AI
            </a>
            {promo.url && (
              <a
                className="inline-flex items-center rounded-md border border-line px-2 py-1 text-xs font-medium text-muted hover:border-accent hover:text-ink"
                href={promo.url}
                target="_blank"
                rel="sponsored noopener noreferrer"
              >
                Sponsor&apos;s page
              </a>
            )}
          </span>
        </div>
      </div>
    </article>
  );
}
