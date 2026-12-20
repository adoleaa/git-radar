import { entries, issues, site } from "@/lib/data";

export const metadata = { title: "Sponsor", description: "Put your product in front of developers who track what is next in open source." };

export default function Sponsor() {
  const n = entries().length;
  const placements = [
    ["Sponsor strip", "Your name and one line in the strip at the foot of every page, alongside the other sponsors. Readers can hide it, so keep the line short and worth reading."],
    ["Sponsored project", "Your open-source repository, as a labelled card in the feed for the dates you book. You write one sentence; the stars, language and licence come from the GitHub API, the same as every other card."],
    ["Newsletter slot", "The same repository as one labelled block in The Daily 5 or the Monday top 10."],
  ];
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-bold tracking-tight">Sponsor {site.name}</h1>
      <p className="mt-2 text-muted">{site.name} is read by developers, founders and engineering leads who want to know which open-source projects are about to matter. Sponsorships pay for the daily scans and keep the site free.</p>
      <dl className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-line bg-card px-3 py-2"><dt className="font-mono text-[11px] uppercase text-muted">Projects tracked</dt><dd className="text-xl font-semibold">{n}</dd></div>
        <div className="rounded-lg border border-line bg-card px-3 py-2"><dt className="font-mono text-[11px] uppercase text-muted">Newsletter issues</dt><dd className="text-xl font-semibold">{issues().length}</dd></div>
        <div className="rounded-lg border border-line bg-card px-3 py-2"><dt className="font-mono text-[11px] uppercase text-muted">Updated</dt><dd className="text-xl font-semibold">Daily</dd></div>
      </dl>
      <h2 className="mt-8 text-lg font-semibold">Placements</h2>
      <ul className="mt-3 space-y-3">
        {placements.map(([t, d]) => (
          <li key={t} className="rounded-xl border border-line bg-card p-4"><div className="font-semibold">{t}</div><p className="mt-1 text-sm text-muted">{d}</p></li>
        ))}
      </ul>
      <h2 className="mt-8 text-lg font-semibold">Rules</h2>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
        <li>A sponsored slot is for a public GitHub repository. We do not sell a card to anything else.</li>
        <li>Sponsored items are always labelled &ldquo;Sponsored&rdquo;, and every link carries <code className="font-mono text-xs">rel=&quot;sponsored&quot;</code>.</li>
        <li>The numbers on a sponsored card are read from GitHub, not supplied by the sponsor.</li>
        <li>Sponsorship never changes rankings, scores or what the editors write.</li>
        <li>No gambling, crypto token sales, or products that collect data without consent.</li>
      </ul>
      <a href={`mailto:${site.contact_email}?subject=${encodeURIComponent(site.name + " sponsorship")}`} className="mt-8 inline-block rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-paper hover:opacity-90">Ask about sponsoring</a>
    </div>
  );
}
