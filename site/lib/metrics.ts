/**
 * Audience numbers for the status page, read from data/metrics/daily.json (written by
 * `python -m radar metrics`). One row per day; a field is absent on a day its source could
 * not be read, and that gap is shown as a gap rather than filled in.
 */

export type MetricRow = { date: string; failed?: string[] } & Record<string, unknown>;

export type Trend = {
  /** The newest reading of this metric. */
  latest: number;
  /** The day that reading was taken. */
  date: string;
  /** Change against the newest reading at least `days` older, or null when there is none yet. */
  change: number | null;
  /** The readings in date order, for a sparkline. */
  series: number[];
};

const DAY = 86400000;

function value(r: MetricRow, key: string): number | null {
  const v = r[key];
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

export function trend(rows: MetricRow[], key: string, days = 7): Trend | null {
  const have = rows
    .filter((r) => value(r, key) !== null)
    .sort((a, b) => a.date.localeCompare(b.date));
  const last = have.at(-1);
  if (!last) return null;
  const latest = value(last, key)!;
  const cutoff = Date.parse(last.date) - days * DAY;
  const before = have.filter((r) => Date.parse(r.date) <= cutoff).at(-1);
  return {
    latest,
    date: last.date,
    change: before ? latest - value(before, key)! : null,
    series: have.map((r) => value(r, key)!),
  };
}

/** "123 (+12 in 7 days)", or just "123" until a week of history exists. */
export function describe(t: Trend | null, days = 7): string {
  if (!t) return "not measured yet";
  const n = t.latest.toLocaleString("en-US");
  if (t.change === null) return n;
  const sign = t.change > 0 ? "+" : t.change < 0 ? "−" : "±";
  return `${n} (${sign}${Math.abs(t.change).toLocaleString("en-US")} in ${days} days)`;
}

/** SVG path for a small line, scaled to fit the box. A flat or single-point series draws a level line. */
export function sparkPath(series: number[], width: number, height: number): string {
  if (series.length === 0) return "";
  const lo = Math.min(...series), hi = Math.max(...series);
  const span = hi - lo || 1;
  const step = series.length > 1 ? width / (series.length - 1) : 0;
  return series
    .map((v, i) => {
      const x = series.length > 1 ? i * step : width / 2;
      const y = hi === lo ? height / 2 : height - ((v - lo) / span) * height;
      return `${i === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(" ");
}
