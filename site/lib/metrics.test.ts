import test from "node:test";
import assert from "node:assert/strict";
import { trend, describe, sparkPath, type MetricRow } from "./metrics.ts";

const rows: MetricRow[] = [
  { date: "2026-12-10", newsletter_subscribers: 100 },
  { date: "2026-12-13", newsletter_subscribers: 110 },
  { date: "2026-12-17", failed: ["newsletter_subscribers"] },
  { date: "2026-12-20", newsletter_subscribers: 130 },
];

test("the change is measured against the newest reading at least a week older", () => {
  const t = trend(rows, "newsletter_subscribers")!;
  assert.equal(t.latest, 130);
  assert.equal(t.date, "2026-12-20");
  assert.equal(t.change, 20, "12-13 is the newest row on or before 12-13");
  assert.deepEqual(t.series, [100, 110, 130]);
});

test("a day the source could not be read is a gap, not a zero", () => {
  const t = trend(rows, "newsletter_subscribers")!;
  assert.ok(!t.series.includes(0));
});

test("no change is claimed before a week of history exists", () => {
  const t = trend([{ date: "2026-12-20", newsletter_subscribers: 5 }], "newsletter_subscribers");
  assert.equal(t!.change, null);
  assert.equal(describe(t), "5");
});

test("a metric never read says so", () => {
  assert.equal(trend(rows, "bluesky_followers"), null);
  assert.equal(describe(null), "not measured yet");
});

test("describe shows the sign of the change", () => {
  assert.equal(describe({ latest: 1200, date: "x", change: 15, series: [] }), "1,200 (+15 in 7 days)");
  assert.equal(describe({ latest: 90, date: "x", change: -3, series: [] }), "90 (−3 in 7 days)");
});

test("the sparkline fits its box", () => {
  assert.equal(sparkPath([], 60, 16), "");
  assert.equal(sparkPath([1, 1], 60, 16), "M0.0 8.0 L60.0 8.0");
  assert.equal(sparkPath([0, 10], 60, 16), "M0.0 16.0 L60.0 0.0");
});
