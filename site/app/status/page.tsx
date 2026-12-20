import { health, latestSocial, metricRows, promotionProblems, promotions, latestDate } from "@/lib/data";
import { prettyDate } from "@/lib/format";
import { describe, sparkPath, trend } from "@/lib/metrics";

/** Audience figures shown on this page, in this order. Each is read on the day it is shown. */
const AUDIENCE: [string, string][] = [
  ["newsletter_subscribers", "Newsletter subscribers"],
  ["bluesky_followers", "Bluesky followers"],
  ["mastodon_followers", "Mastodon followers"],
];

function socialSummary(): string {
  const s = latestSocial();
  if (!s) return "not started";
  const parts = Object.entries(s.platforms || {}).map(([k, v]) => `${k}: ${v.status || "not started"}`);
  if (parts.length) return `${prettyDate(s.date)}, ${parts.join("; ")}`;
  if (s.review?.skipped) return `${prettyDate(s.date)}, skipped in review`;
  if (s.review?.issue) return `${prettyDate(s.date)}, waiting for review in issue #${s.review.issue}`;
  return `${prettyDate(s.date)}, composed, no platform set up`;
}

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
    ["Social thread", socialSummary()],
    ["Directory filled", h.directory_target ? `${h.directory_total || 0} of ${h.directory_target}${h.directory_complete ? " (complete)" : ""}` : "not started"],
  ];
  const metrics = metricRows();
  const audience = AUDIENCE.map(([key, label]) => ({ key, label, t: trend(metrics, key) }));
  const latestMetrics = metrics.at(-1);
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
      {(latestSocial()?.warnings || []).map((w) => (
        <p key={w} className="mt-3 rounded-lg border border-warm/50 px-3 py-2 text-sm">{w}</p>
      ))}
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
      <h2 className="mt-8 text-lg font-semibold tracking-tight">Audience</h2>
      <p className="mt-1 text-sm text-muted">
        Read from each service on the day shown{latestMetrics ? `, last on ${prettyDate(latestMetrics.date)}` : ""}.
        {latestMetrics?.failed?.length ? ` Could not be read that day: ${latestMetrics.failed.join(", ")}.` : ""}
      </p>
      <dl className="mt-3 divide-y divide-line rounded-xl border border-line bg-card">
        {audience.map(({ key, label, t }) => (
          <div key={key} className="flex items-center justify-between gap-3 px-4 py-2 text-sm">
            <dt className="text-muted">{label}</dt>
            <dd className="flex items-center gap-3 font-mono">
              {t && t.series.length > 1 && (
                <svg width="60" height="16" viewBox="-1 -1 62 18" aria-hidden="true" className="text-accent">
                  <path d={sparkPath(t.series.slice(-30), 60, 16)} fill="none" stroke="currentColor" strokeWidth="1.5" />
                </svg>
              )}
              {describe(t)}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
