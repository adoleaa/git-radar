import Link from "next/link";
import Directory from "@/components/Directory";
import { NewsletterBlock } from "@/components/Chrome";
import { cardData, categories, directoryEntries, health, launchMonths, site } from "@/lib/data";
import { fmt, monthLabel, prettyDate } from "@/lib/format";

export const metadata = {
  title: "Directory: the open-source projects that launched in the last 6 months",
  description:
    "Every project launched in the last six months that gained a real following on GitHub, ranked by stars and filterable by category, language and launch month.",
};

export default function DirectoryPage() {
  const items = directoryEntries();
  const months = launchMonths();
  const h = health() as Record<string, string | number | boolean | null>;
  const from = typeof h.directory_window_from === "string" ? h.directory_window_from : "";
  const target = Number(h.directory_target || 0);
  const stars = items.reduce((n, e) => n + e.stars, 0);
  const top = items[0];

  return (
    <>
      <section className="mb-8 max-w-3xl">
        <p className="font-mono text-xs uppercase tracking-wider text-accent">
          Directory{from ? ` · launched since ${prettyDate(from)}` : ""}
        </p>
        <h1 className="mt-2 text-3xl font-bold leading-tight tracking-tight sm:text-4xl">
          The projects that launched in the last six months.
        </h1>
        <p className="mt-3 text-muted">
          The daily radar catches what is moving today. This is the back catalogue: every repository created in the
          window that has gained a real following since, written up and checked the same way. Ranked by the stars each
          one has earned since it launched.
        </p>
      </section>

      {items.length === 0 ? (
        <p className="rounded-xl border border-line bg-card px-4 py-10 text-center text-sm text-muted">
          The directory is still being built. Projects appear here in batches as each one is written up and checked.
        </p>
      ) : (
        <>
          <dl className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              ["Projects listed", target && items.length < target ? `${items.length} of ${target}` : String(items.length)],
              ["Stars between them", fmt(stars)],
              ["Launch months", String(months.length)],
              ["Biggest", top ? `${top.title} · ${fmt(top.stars)}` : "n/a"],
            ].map(([k, v]) => (
              <div key={k} className="rounded-xl border border-line bg-card p-3">
                <dt className="font-mono text-[11px] uppercase tracking-wider text-muted">{k}</dt>
                <dd className="mt-1 truncate text-sm font-semibold" title={v}>{v}</dd>
              </div>
            ))}
          </dl>

          <Directory items={items.map(cardData)} categories={categories} />

          <div className="mt-12 space-y-8">
            <NewsletterBlock />
            <section>
              <h2 className="text-lg font-semibold">By launch month</h2>
              <div className="mt-3 flex flex-wrap gap-2">
                {months.map((m) => (
                  <span key={m.month} className="rounded-lg border border-line bg-card px-3 py-1.5 text-sm">
                    {monthLabel(m.month)} <span className="font-mono text-xs text-muted">{m.count}</span>
                  </span>
                ))}
              </div>
              <p className="mt-4 text-sm text-muted">
                Ranked by total stars, which is what GitHub can actually report for a period. A repository that existed
                before {from ? prettyDate(from) : "the window"} is not in this directory however fast it is growing, so
                look to the{" "}
                <Link href="/" className="text-accent hover:underline">
                  daily radar
                </Link>{" "}
                for those. Reuse any of this under{" "}
                <a href="https://creativecommons.org/licenses/by/4.0/" rel="license noopener" target="_blank" className="underline">
                  CC BY 4.0
                </a>{" "}
                with a link back. Something missing?{" "}
                <a href={site.suggest_repo_url} target="_blank" rel="noopener noreferrer" className="text-accent hover:underline">
                  Suggest a repo
                </a>
                .
              </p>
            </section>
          </div>
        </>
      )}
    </>
  );
}
