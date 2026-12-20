import { health, promotionProblems, promotions, latestDate } from "@/lib/data";
import { prettyDate } from "@/lib/format";

export const metadata = { title: "Status", robots: { index: false } };

export default function Status() {
  const h = health() as Record<string, string | number | null>;
  const live = promotions("site");
  const liveMail = promotions("newsletter");
  const broken = promotionProblems();
  const lastPublish = h.last_publish ? String(h.last_publish) : "";
  const stale = !h.publish_is_today;
  const rows: [string, string][] = [
    ["Last daily edition", lastPublish ? prettyDate(lastPublish) : "has not run yet"],
    ["Checked", h.date ? prettyDate(String(h.date)) : prettyDate(latestDate())],
    ["Projects tracked", String(h.entries_total ?? "n/a")],
    ["Published today", stale ? "0" : String(h.published_today ?? "n/a")],
    ["Rejected today", stale ? "0" : String(h.rejected_today ?? "n/a")],
    ["Errors today", stale ? "0" : String(h.errors_today ?? "n/a")],
    ["Filtered out as suspicious", h.filtered_as_suspicious != null
      ? `${h.filtered_as_suspicious}${Number(h.filtered_as_batches) > 0 ? `, of which ${h.filtered_as_batches} were look-alike batches` : ""}`
      : "n/a"],
    ["AI spend that day", h.spend_usd_today != null ? `$${Number(h.spend_usd_today).toFixed(2)} of $${h.budget_usd} cap` : "n/a"],
    ["Sponsored placements live", `${live.length} on the site, ${liveMail.length} in the newsletter`],
    ["Directory filled", h.directory_target ? `${h.directory_total || 0} of ${h.directory_target}${h.directory_complete ? " (complete)" : ""}` : "not started"],
  ];
  return (
    <div className="mx-auto max-w-xl">
      <h1 className="text-2xl font-bold tracking-tight">Status</h1>
      {h.stopped && <p className="mt-3 rounded-lg border border-warm/50 px-3 py-2 text-sm">Last run stopped early: {String(h.stopped)}</p>}
      {stale && (
        <p className="mt-3 rounded-lg border border-warm/50 px-3 py-2 text-sm">
          The daily edition has not run today. The last one was{" "}
          {lastPublish ? prettyDate(lastPublish) : "never"}, so the feed below it is yesterday&apos;s.
          The schedule retries later today; if it keeps missing, run it by hand from the Actions tab.
        </p>
      )}
      {h.stopped ? (
        <p className="mt-3 rounded-lg border border-warm/50 px-3 py-2 text-sm">
          The last daily edition stopped early: {String(h.stopped)}
        </p>
      ) : null}
      {broken.length > 0 && (
        <div className="mt-3 rounded-lg border border-warm/50 px-3 py-2 text-sm">
          <p>
            {broken.length} sponsored placement{broken.length === 1 ? "" : "s"} will not show. Fix in config/radar.json:
          </p>
          <ul className="mt-1 list-disc pl-5 text-muted">
            {broken.map((b) => <li key={b}>{b}</li>)}
          </ul>
        </div>
      )}
      <dl className="mt-6 divide-y divide-line rounded-xl border border-line bg-card">
        {rows.map(([k, v]) => (
          <div key={k} className="flex justify-between px-4 py-2 text-sm"><dt className="text-muted">{k}</dt><dd className="font-mono">{v}</dd></div>
        ))}
      </dl>
    </div>
  );
}
