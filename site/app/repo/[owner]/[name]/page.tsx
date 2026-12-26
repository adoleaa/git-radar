import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { CopyButton, SaveButton, ShareButton } from "@/components/Actions";
import { NewsletterBlock } from "@/components/Chrome";
import JsonLd from "@/components/JsonLd";
import LangBadge from "@/components/LangBadge";
import RepoCard from "@/components/RepoCard";
import { SOURCE_LABEL, cardData, categories, entries, entry, site, slug } from "@/lib/data";
import { repoLd } from "@/lib/jsonld";
import { exploreLinks } from "@/lib/explore";
import { fmt, prettyDate } from "@/lib/format";

type P = { params: Promise<{ owner: string; name: string }> };

export const dynamicParams = false;
export function generateStaticParams() {
  const list = entries().map((e) => ({ owner: e.owner, name: e.name }));
  // A static export needs at least one path; "_/_" renders the not-found page on day one.
  return list.length ? list : [{ owner: "_", name: "_" }];
}

export async function generateMetadata({ params }: P): Promise<Metadata> {
  const { owner, name } = await params;
  const e = entry(owner, name);
  if (!e) return {};
  const image = { url: `/repo/${e.owner}/${e.name}/share.png`, width: 1200, height: 630, alt: `${e.title}: ${e.summary}` };
  return {
    title: `${e.title} (${e.id})`,
    description: e.summary,
    alternates: { canonical: `/repo/${e.owner}/${e.name}/` },
    openGraph: { siteName: site.name, type: "article", title: `${e.title} (${e.id})`, description: e.summary, url: `/repo/${e.owner}/${e.name}/`, images: [image] },
    twitter: { card: "summary_large_image", images: [image.url] },
  };
}

function StarChart({ points }: { points: { date: string; stars: number }[] }) {
  if (points.length < 2) return <p className="text-sm text-muted">Star history builds up as Git Radar scans the project each day.</p>;
  const W = 560, H = 140, pad = 28;
  const min = Math.min(...points.map((p) => p.stars));
  const max = Math.max(...points.map((p) => p.stars));
  const span = max - min || 1;
  const x = (i: number) => pad + (i * (W - pad * 2)) / (points.length - 1);
  const y = (s: number) => H - pad - ((s - min) / span) * (H - pad * 2);
  const d = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.stars).toFixed(1)}`).join("");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full text-accent" role="img" aria-label={`Stars grew from ${fmt(min)} to ${fmt(max)}`}>
      <path d={`${d}L${x(points.length - 1)} ${H - pad}L${x(0)} ${H - pad}Z`} fill="currentColor" opacity=".08" />
      <path d={d} fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
      <text x={pad} y={H - 8} className="fill-current text-[10px] text-muted" fill="currentColor" opacity=".6">{points[0].date}</text>
      <text x={W - pad} y={H - 8} textAnchor="end" fill="currentColor" opacity=".6" className="text-[10px]">{points[points.length - 1].date}</text>
      <text x={W - pad} y={y(max) - 6} textAnchor="end" fill="currentColor" className="text-[11px] font-semibold">★ {fmt(max)}</text>
    </svg>
  );
}

export default async function RepoPage({ params }: P) {
  const { owner, name } = await params;
  const e = entry(owner, name);
  if (!e) notFound();
  const cat = categories.find((c) => c.slug === e.category);
  const related = entries().filter((x) => x.category === e.category && x.id !== e.id).slice(0, 3);
  const path = `/repo/${e.owner}/${e.name}/`;

  return (
    <article className="mx-auto max-w-3xl">
      <JsonLd data={repoLd(site, e)} />
      <nav className="mb-4 text-sm text-muted">
        <Link href="/" className="hover:text-ink">All</Link>
        {cat && <> / <Link href={`/category/${cat.slug}/`} className="hover:text-ink">{cat.name}</Link></>}
      </nav>
      <header className="flex gap-4">
        <LangBadge language={e.language} size={52} />
        <div className="min-w-0">
          <h1 className="text-2xl font-bold tracking-tight">{e.title}</h1>
          <p className="font-mono text-sm text-muted">{e.id}</p>
        </div>
      </header>

      <p className="mt-5 text-lg leading-relaxed">{e.summary}</p>

      {e.gone_since && (
        <div role="note" className="mt-5 rounded-lg border border-line bg-card px-4 py-3 text-sm">
          <p className="font-semibold">No longer on GitHub</p>
          <p className="mt-1 text-muted">
            GitHub stopped returning this repository when we checked on {prettyDate(e.gone_since)}. It may have been deleted, made
            private or taken down. The page is kept as a record: its text and numbers are from {prettyDate(e.last_updated)} or
            earlier, and its GitHub links and install command have been removed.
          </p>
        </div>
      )}

      <dl className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ["Stars", `★ ${fmt(e.stars)}`],
          ["Last 7 days", e.stars_7d ? `+${fmt(e.stars_7d)}` : "n/a"],
          ["Language", e.language || "n/a"],
          ["License", e.license && e.license !== "NOASSERTION" ? e.license : "Not stated"],
        ].map(([k, v]) => (
          <div key={k} className="rounded-lg border border-line bg-card px-3 py-2">
            <dt className="font-mono text-[11px] uppercase tracking-wider text-muted">{k}</dt>
            <dd className="font-semibold">{v}</dd>
          </div>
        ))}
      </dl>

      <div className="mt-5 flex flex-wrap gap-2">
        {!e.gone_since && <a href={e.url} target="_blank" rel="noopener noreferrer" className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-paper hover:opacity-90">View on GitHub</a>}
        {e.homepage && <a href={e.homepage} target="_blank" rel="noopener noreferrer nofollow" className="rounded-lg border border-line px-4 py-2 text-sm font-semibold hover:border-accent">Website</a>}
        <ShareButton path={path} title={e.title} />
        <SaveButton id={e.id} />
      </div>

      {e.why_trending && (
        <section className="mt-8">
          <h2 className="font-mono text-xs uppercase tracking-wider text-muted">Why it&apos;s trending</h2>
          <p className="mt-1">{e.why_trending}</p>
        </section>
      )}

      {e.highlights.length > 0 && (
        <section className="mt-6">
          <h2 className="font-mono text-xs uppercase tracking-wider text-muted">Highlights</h2>
          <ul className="mt-1 list-disc space-y-1 pl-5">{e.highlights.map((h) => <li key={h}>{h}</li>)}</ul>
        </section>
      )}

      {e.install_command && !e.gone_since && (
        <section className="mt-6">
          <h2 className="font-mono text-xs uppercase tracking-wider text-muted">Try it</h2>
          <div className="mt-1 flex items-center gap-2 rounded-lg border border-line bg-card px-3 py-2">
            <code className="min-w-0 flex-1 overflow-x-auto whitespace-nowrap font-mono text-sm">{e.install_command}</code>
            <CopyButton text={e.install_command} label="Copy" />
          </div>
          <p className="mt-1 text-xs text-muted">Copied from the project&apos;s README. Read the source before running commands from the internet.</p>
        </section>
      )}

      {!e.gone_since && (
        <section className="mt-8">
          <h2 className="font-mono text-xs uppercase tracking-wider text-muted">Explore this repo</h2>
          <p className="mt-1 text-sm text-muted">
            Ways to size it up without cloning it. Each one opens a third-party service, named below the link.
          </p>
          <ul className="mt-3 grid gap-2 sm:grid-cols-2">
            {exploreLinks(e.id, e.install_command).map((l) => (
              <li key={l.href}>
                <a
                  href={l.href}
                  target="_blank"
                  rel="noopener noreferrer nofollow"
                  className="block rounded-lg border border-line bg-card px-3 py-2 transition hover:border-accent"
                >
                  <span className="text-sm font-semibold">{l.label}</span>
                  <span className="mt-0.5 block text-xs text-muted">{l.note}</span>
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-8">
        <h2 className="font-mono text-xs uppercase tracking-wider text-muted">Star history</h2>
        <div className="mt-2 rounded-lg border border-line bg-card p-2"><StarChart points={e.stars_history} /></div>
        <p className="mt-1 text-xs text-muted">Measured by Git Radar since it first saw this project.{!e.gone_since && " For the full history since launch, see the star history link above."}</p>
      </section>

      <section className="mt-8 grid gap-6 sm:grid-cols-2">
        <div>
          <h2 className="font-mono text-xs uppercase tracking-wider text-muted">Spotted on</h2>
          <ul className="mt-1 space-y-1 text-sm">
            {e.sources.map((s) => <li key={s}>{SOURCE_LABEL[s] || s}</li>)}
            {e.discussions.map((d) => (
              <li key={d.url}><a href={d.url} target="_blank" rel="noopener noreferrer" className="text-accent hover:underline">{d.title || d.url}</a></li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">First seen {prettyDate(e.first_seen)}. Numbers refreshed {prettyDate(e.last_updated)}.</p>
        </div>
        <div>
          <h2 className="font-mono text-xs uppercase tracking-wider text-muted">Tags</h2>
          <ul className="mt-1 flex flex-wrap gap-1.5">
            {e.tags.map((t) => <li key={t} className="rounded-md border border-line px-2 py-0.5 font-mono text-xs text-muted">{t}</li>)}
            {e.language && <li><Link href={`/language/${slug(e.language)}/`} className="rounded-md border border-line px-2 py-0.5 font-mono text-xs text-accent">{e.language}</Link></li>}
          </ul>
          {e.alternatives.length > 0 && (
            <>
              <h2 className="mt-4 font-mono text-xs uppercase tracking-wider text-muted">Alternatives</h2>
              <ul className="mt-1 space-y-1 text-sm">
                {e.alternatives.map((a) => <li key={a}><a href={`https://github.com/${a}`} target="_blank" rel="noopener noreferrer" className="text-accent hover:underline">{a}</a></li>)}
              </ul>
            </>
          )}
        </div>
      </section>

      <p className="mt-8 rounded-lg border border-line bg-card px-3 py-2 text-xs text-muted">
        This entry was written by {e.written_by?.editor ? <span className="font-mono">{e.written_by.editor}</span> : "an AI model"} from the project&apos;s README and GitHub data, then checked by {e.written_by?.checker ? <span className="font-mono">{e.written_by.checker}</span> : "a second model"} and automated checks. Stars and other numbers come straight from the GitHub API. Reuse this text under{" "}
        <a href="https://creativecommons.org/licenses/by/4.0/" rel="license noopener" target="_blank" className="underline">CC BY 4.0</a> with a link back to this page.
      </p>

      {related.length > 0 && (
        <section className="mt-12">
          <h2 className="mb-3 text-lg font-semibold">More in {cat?.name}</h2>
          <div className="grid gap-3">{related.map((r) => <RepoCard key={r.id} e={cardData(r)} />)}</div>
        </section>
      )}
      <div className="mt-12"><NewsletterBlock compact /></div>
    </article>
  );
}
