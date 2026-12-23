import Link from "next/link";
import { NewsletterBlock, Sidebar } from "@/components/Chrome";
import Feed from "@/components/Feed";
import RepoCard from "@/components/RepoCard";
import { cardData, categories, dailyEntries, days, directoryEntries, entries, latestDate, promotions, site } from "@/lib/data";
import PromotedCard from "@/components/PromotedCard";
import { prettyDate } from "@/lib/format";

export default function Home() {
  const all = entries();
  const daily = dailyEntries();
  const directory = directoryEntries();
  const latest = latestDate();
  const promoted = promotions("site");
  const todayIds = new Set(days()[0]?.ids || []);
  const fresh = all.filter((e) => todayIds.has(e.id)).slice(0, 6);
  const byCat = categories
    .map((c) => ({ ...c, items: daily.filter((e) => e.category === c.slug) }))
    .filter((c) => c.items.length >= 2)
    .sort((a, b) => b.items.length - a.items.length);

  return (
    <>
      <section className="mb-10 max-w-3xl">
        <p className="font-mono text-xs uppercase tracking-wider text-accent">Updated {prettyDate(latest)} · {all.length} projects tracked</p>
        <h1 className="mt-2 text-3xl font-bold leading-tight tracking-tight sm:text-4xl">The open-source projects the world is starting to use.</h1>
        <p className="mt-3 text-muted">
          Scanned every day from GitHub Trending, new fast-rising repos, Hacker News and Reddit. Each entry is written by an AI model, named on the entry, and checked against the
          project&apos;s README and live GitHub data.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link href="/newsletter/" className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-paper hover:opacity-90">Get the daily 5</Link>
          <Link href="/directory/" className="rounded-lg border border-line px-4 py-2 text-sm font-semibold hover:border-accent">Browse the directory</Link>
          <a href={site.suggest_repo_url} target="_blank" rel="noopener noreferrer" className="rounded-lg border border-line px-4 py-2 text-sm font-semibold hover:border-accent">Suggest a repo</a>
        </div>
      </section>

      <div className="grid gap-10 lg:grid-cols-[220px_minmax(0,1fr)]">
        <div className="hidden lg:block"><div className="sticky top-20"><Sidebar active="all" /></div></div>
        <div className="min-w-0 space-y-12">
          {fresh.length > 0 && (
            <section>
              <div className="mb-3 flex items-baseline justify-between">
                <h2 className="text-lg font-semibold">New today <span className="font-mono text-sm font-normal text-muted">{todayIds.size}</span></h2>
                <span className="flex gap-4">
                  <Link href={`/edition/${latest}/`} className="text-sm text-accent hover:underline">This edition</Link>
                  <Link href="/new/" className="text-sm text-accent hover:underline">All by day</Link>
                </span>
              </div>
              <div className="grid gap-3">{fresh.map((e) => <RepoCard key={e.id} e={cardData(e)} />)}</div>
            </section>
          )}

          {promoted.length > 0 && (
            <section>
              <h2 className="mb-3 text-lg font-semibold">Sponsored</h2>
              <div className="grid gap-3">{promoted.map((p) => <PromotedCard key={p.promo.sponsor + p.promo.repo} placed={p} />)}</div>
            </section>
          )}

          <Feed items={daily.map(cardData)} title="On the radar" updated={prettyDate(latest)} sources="GitHub, Hacker News, Reddit" pageSize={15} />

          {directory.length > 0 && (
            <section>
              <div className="mb-3 flex items-baseline justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold">Launched in the last 6 months <span className="font-mono text-sm font-normal text-muted">{directory.length}</span></h2>
                  <p className="text-sm text-muted">The back catalogue, ranked by the stars each project has gained since it launched.</p>
                </div>
                <Link href="/directory/" className="shrink-0 text-sm text-accent hover:underline">Browse the directory</Link>
              </div>
              <div className="grid gap-3">{directory.slice(0, 3).map((e) => <RepoCard key={e.id} e={cardData(e)} />)}</div>
            </section>
          )}

          <NewsletterBlock />

          {byCat.slice(0, 6).map((c) => (
            <section key={c.slug}>
              <div className="mb-3 flex items-baseline justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold">{c.name} <span className="font-mono text-sm font-normal text-muted">{c.items.length}</span></h2>
                  <p className="text-sm text-muted">{c.blurb}</p>
                </div>
                <Link href={`/category/${c.slug}/`} className="shrink-0 text-sm text-accent hover:underline">See all</Link>
              </div>
              <div className="grid gap-3">{c.items.slice(0, 3).map((e) => <RepoCard key={e.id} e={cardData(e)} />)}</div>
            </section>
          ))}
        </div>
      </div>
    </>
  );
}
