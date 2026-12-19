import Link from "next/link";
import { categories, dailyEntries, directoryEntries, entries, languages, site } from "@/lib/data";
import SearchDialog from "./SearchDialog";
import ThemeToggle from "./ThemeToggle";

export function Header() {
  return (
    <header className="sticky top-0 z-30 border-b border-line bg-paper/90 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <RadarMark />
          <span>{site.name}</span>
        </Link>
        <nav className="ml-2 hidden items-center gap-4 text-sm text-muted md:flex">
          <Link href="/new/" className="hover:text-ink">New</Link>
          <Link href="/directory/" className="hover:text-ink">Directory</Link>
          <Link href="/categories/" className="hover:text-ink">Categories</Link>
          <Link href="/languages/" className="hover:text-ink">Languages</Link>
          <Link href="/newsletter/" className="hover:text-ink">Newsletter</Link>
          <Link href="/sponsor/" className="hover:text-ink">Sponsor</Link>
          <Link href="/saved/" className="hover:text-ink">Saved</Link>
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <SearchDialog />
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}

export function RadarMark({ size = 22 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden className="text-accent">
      <circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" strokeWidth="1.6" opacity=".35" />
      <circle cx="12" cy="12" r="5.5" fill="none" stroke="currentColor" strokeWidth="1.6" opacity=".6" />
      <path d="M12 12 L19.5 6.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      <circle cx="12" cy="12" r="1.8" fill="currentColor" />
    </svg>
  );
}

export function SponsorBar() {
  const items = site.sponsors?.length ? site.sponsors : [];
  return (
    <aside aria-label="Sponsors" className="border-b border-line bg-card/60">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-1 px-4 py-2 text-xs text-muted">
        <span className="font-mono uppercase tracking-wider">Sponsors</span>
        {items.map((s) => (
          <a key={s.name} href={s.url} className="hover:text-ink" rel={s.house ? undefined : "sponsored noopener"} target={s.house ? undefined : "_blank"}>
            <strong className="font-semibold text-ink">{s.house ? "+ " : ""}{s.name}</strong>
            <span className="ml-1.5">{s.blurb}</span>
          </a>
        ))}
      </div>
    </aside>
  );
}

export function Sidebar({ active }: { active?: string }) {
  const all = entries();
  const daily = dailyEntries();
  const directory = directoryEntries();
  const counts = new Map<string, number>();
  for (const e of all) counts.set(e.category, (counts.get(e.category) || 0) + 1);
  const langs = languages().slice(0, 10);
  const item = (href: string, label: string, n: number, key: string) => (
    <li key={key}>
      <Link href={href} className={`flex justify-between rounded-md px-2 py-1 text-sm hover:bg-card ${active === key ? "bg-card font-medium text-ink" : "text-muted"}`}>
        <span>{label}</span>
        <span className="font-mono text-xs">{n}</span>
      </Link>
    </li>
  );
  return (
    <nav aria-label="Browse" className="space-y-6">
      <div>
        <h2 className="mb-1 px-2 font-mono text-[11px] uppercase tracking-wider text-muted">Browse</h2>
        <ul>
          {item("/", "On the radar", daily.length, "all")}
          {item("/new/", "New by day", daily.length, "new")}
          {directory.length > 0 && item("/directory/", "Directory", directory.length, "directory")}
        </ul>
      </div>
      <div>
        <h2 className="mb-1 px-2 font-mono text-[11px] uppercase tracking-wider text-muted">Categories</h2>
        <ul>{categories.filter((c) => counts.get(c.slug)).map((c) => item(`/category/${c.slug}/`, c.name, counts.get(c.slug) || 0, `cat:${c.slug}`))}</ul>
      </div>
      <div>
        <h2 className="mb-1 px-2 font-mono text-[11px] uppercase tracking-wider text-muted">Languages</h2>
        <ul>{langs.map((l) => item(`/language/${l.slug}/`, l.name, l.count, `lang:${l.slug}`))}</ul>
        <Link href="/languages/" className="px-2 text-xs text-accent hover:underline">All languages</Link>
      </div>
    </nav>
  );
}

export function NewsletterBlock({ compact = false }: { compact?: boolean }) {
  return (
    <section className={`rounded-xl border border-accent/40 bg-accent-soft ${compact ? "p-4" : "p-6"}`}>
      <h2 className="text-lg font-semibold">5 trending repos every morning</h2>
      <p className="mt-1 text-sm text-muted">One short email a day, plus the week&apos;s top 10 on Mondays. Free. Unsubscribe any time.</p>
      <form action={site.newsletter_signup_url} method="post" target="_blank" className="mt-3 flex max-w-md gap-2">
        <label htmlFor={compact ? "nl-email-c" : "nl-email"} className="sr-only">Email address</label>
        <input id={compact ? "nl-email-c" : "nl-email"} type="email" name="email" required placeholder="you@example.com" className="min-w-0 flex-1 rounded-lg border border-line bg-card px-3 py-2 text-sm" />
        <button type="submit" className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-paper hover:opacity-90">Get the daily 5</button>
      </form>
    </section>
  );
}

export function Footer() {
  return (
    <footer className="mt-16 border-t border-line">
      <div className="mx-auto grid max-w-6xl gap-6 px-4 py-10 text-sm text-muted md:grid-cols-3">
        <div>
          <div className="flex items-center gap-2 font-semibold text-ink"><RadarMark size={18} />{site.name}</div>
          <p className="mt-2 max-w-xs">{site.tagline} Entries are written by AI models, checked against each project&apos;s README and GitHub data, and published automatically.</p>
        </div>
        <ul className="space-y-1">
          <li><Link href="/directory/" className="hover:text-ink">6-month directory</Link></li>
          <li><Link href="/about/" className="hover:text-ink">How it works</Link></li>
          <li><Link href="/newsletter/" className="hover:text-ink">Newsletter archive</Link></li>
          <li><Link href="/sponsor/" className="hover:text-ink">Sponsor</Link></li>
          <li><a href={site.suggest_repo_url} className="hover:text-ink" target="_blank" rel="noopener noreferrer">Suggest a repo</a></li>
        </ul>
        <ul className="space-y-1">
          <li><a href="/feed.xml" className="hover:text-ink">RSS feed</a></li>
          <li><Link href="/status/" className="hover:text-ink">Status</Link></li>
          <li><Link href="/privacy/" className="hover:text-ink">Privacy</Link></li>
          <li>Entries <a href="https://creativecommons.org/licenses/by/4.0/" className="underline hover:text-ink" rel="license noopener" target="_blank">CC BY 4.0</a>, code MIT</li>
          <li>Not affiliated with GitHub, Inc.</li>
        </ul>
      </div>
    </footer>
  );
}
