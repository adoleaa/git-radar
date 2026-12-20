import { health, misconfiguredPromotions, promotions, latestDate } from "@/lib/data";
import { prettyDate } from "@/lib/format";

export const metadata = { title: "Status", robots: { index: false } };

export default function Status() {
  const h = health() as Record<string, string | number | null>;
  const live = promotions("site");
  const liveMail = promotions("newsletter");
  const broken = misconfiguredPromotions();
  const rows: [string, string][] = [
    ["Last daily run", h.date ? prettyDate(String(h.date)) : prettyDate(latestDate())],
    ["Projects tracked", String(h.entries_total ?? "n/a")],
    ["Published in the last run", String(h.published_today ?? "n/a")],
    ["Rejected in the last run", String(h.rejected_today ?? "n/a")],
    ["Errors in the last run", String(h.errors_today ?? "n/a")],
    ["AI spend that day", h.spend_usd_today != null ? `$${Number(h.spend_usd_today).toFixed(2)} of $${h.budget_usd} cap` : "n/a"],
    ["Sponsored placements live", `${live.length} on the site, ${liveMail.length} in the newsletter`],
    ["Directory filled", h.directory_target ? `${h.directory_total || 0} of ${h.directory_target}${h.directory_complete ? " (complete)" : ""}` : "not started"],
  ];
  return (
    <div className="mx-auto max-w-xl">
      <h1 className="text-2xl font-bold tracking-tight">Status</h1>
      {h.stopped && <p className="mt-3 rounded-lg border border-warm/50 px-3 py-2 text-sm">Last run stopped early: {String(h.stopped)}</p>}
      {broken.length > 0 && (
        <p className="mt-3 rounded-lg border border-warm/50 px-3 py-2 text-sm">
          {broken.length} sponsored placement{broken.length === 1 ? " has" : "s have"} a missing or malformed date and will never show:{" "}
          {broken.map((p) => p.sponsor || "(no sponsor name)").join(", ")}. Fix the dates in config/radar.json.
        </p>
      )}
      <dl className="mt-6 divide-y divide-line rounded-xl border border-line bg-card">
        {rows.map(([k, v]) => (
          <div key={k} className="flex justify-between px-4 py-2 text-sm"><dt className="text-muted">{k}</dt><dd className="font-mono">{v}</dd></div>
        ))}
      </dl>
    </div>
  );
}
