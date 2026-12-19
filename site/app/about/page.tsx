import { site } from "@/lib/data";

export const metadata = { title: "How it works" };

const steps = [
  ["Collect, every 6 hours", "Git Radar reads GitHub Trending in several languages, searches GitHub for young repositories gaining stars fast, and picks up GitHub links that are being discussed on Hacker News and Reddit. It records every project's star count each day."],
  ["Score, no AI involved", "Projects are ranked by star growth relative to their size, how many places they are being talked about, recent activity and how new they are. Repositories that look like fake-star or download-lure schemes are filtered out before anything else happens."],
  ["Write, with AI", "For the top candidates, an AI editor (Claude or an open or free model, named on every entry) reads the README and writes a short original summary, why it is trending, a category and tags. It rejects spam, scams, malware and placeholder projects. READMEs are treated as untrusted text, so instructions hidden in them are ignored."],
  ["Check, twice", "Automated checks make sure every number comes from the GitHub API, that install commands appear in the README, and that suggested alternatives really exist. Then a second, independent model compares the entry with the README and rejects anything it cannot confirm."],
  ["The 6-month directory", "Alongside the daily radar, Git Radar keeps a directory of projects launched in the last six months, ranked by the stars each has gained since launch. GitHub can only sort by total stars, never by stars gained in a period, so the directory lists repositories created inside the window rather than claiming a growth ranking it cannot measure. An older project that is surging belongs to the daily radar instead. It is filled in small batches and every entry is written and checked the same way."],
  ["Publish", "Entries that pass go live on this site and in the RSS feed straight away. The newsletter is built from the same entries every morning, so the site and the emails always match."],
];

export default function About() {
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-bold tracking-tight">How {site.name} works</h1>
      <p className="mt-2 text-muted">{site.tagline} The whole pipeline runs on a schedule, with no one picking entries by hand.</p>
      <ol className="mt-8 space-y-6">
        {steps.map(([t, d], i) => (
          <li key={t} className="flex gap-4">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-accent-soft font-mono text-sm font-semibold text-accent">{i + 1}</span>
            <div><h2 className="font-semibold">{t}</h2><p className="mt-1 text-sm leading-relaxed text-muted">{d}</p></div>
          </li>
        ))}
      </ol>
      <p className="mt-10 text-sm text-muted">Spotted a mistake? <a className="text-accent underline" href={`mailto:${site.contact_email}`}>Tell us</a> and it will be corrected. {site.name} is not affiliated with GitHub, Inc.</p>
    </div>
  );
}
