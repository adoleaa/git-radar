import { entries, site } from "@/lib/data";

export const dynamic = "force-static";

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export function GET() {
  const items = [...entries()]
    .sort((a, b) => b.first_seen.localeCompare(a.first_seen) || b.score - a.score)
    .slice(0, 50)
    .map((e) => {
      const link = `${site.url}/repo/${e.owner}/${e.name}/`;
      return `<item><title>${esc(`${e.title} (${e.id})`)}</title><link>${link}</link><guid isPermaLink="true">${link}</guid><pubDate>${new Date(e.first_seen + "T06:00:00Z").toUTCString()}</pubDate><category>${esc(e.category)}</category><description>${esc(e.summary + (e.why_trending ? " " + e.why_trending : ""))}</description></item>`;
    })
    .join("");
  const xml = `<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>${esc(site.name)}</title><link>${site.url}</link><description>${esc(site.tagline)}</description><language>en</language><copyright>Entries CC BY 4.0, ${esc(site.name)}</copyright>${items}</channel></rss>`;
  return new Response(xml, { headers: { "Content-Type": "application/rss+xml; charset=utf-8" } });
}
