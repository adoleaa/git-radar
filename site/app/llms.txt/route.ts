import { categories, editions, entries, languages, latestDate, site } from "@/lib/data";

export const dynamic = "force-static";

/**
 * /llms.txt (llmstxt.org): a plain map of the site for language models and AI search agents.
 * Rebuilt on every deploy, so it always names the current edition. Same rules as the pages:
 * summaries as published, no popularity figures.
 */
export function GET() {
  const url = site.url.replace(/\/$/, "");
  const used = new Set(entries().map((e) => e.category));
  const latest = editions()[0];
  const lines = [
    `# ${site.name}`,
    "",
    `> ${site.tagline} Updated ${latestDate()}.`,
    "",
    `${site.name} finds open-source GitHub repositories that are starting to gain attention, from GitHub Trending, GitHub search, Hacker News and Reddit. ` +
      "An AI model writes each summary from the project's README; automated checks and a second, independent model reject anything that cannot be confirmed " +
      "against the README and the GitHub API. Paid placements are labelled Sponsored and never summarised by the AI. " +
      `Written content is licensed CC BY 4.0: quote it with a link to the entry on ${url}.`,
    "",
    "## Start here",
    "",
    `- [How it works](${url}/about/): collection, scoring, writing and fact-checking`,
    latest ? `- [Latest edition, ${latest.date}](${url}/edition/${latest.date}/): the projects added that day` : "",
    `- [New by day](${url}/new/): every edition, newest first`,
    `- [Directory](${url}/directory/): projects launched in the last six months`,
    `- [Newsletter](${url}/newsletter/): the Daily 5 by email, and the archive`,
    `- [RSS feed](${url}/feed.xml)`,
    "",
    "## Categories",
    "",
    ...categories.filter((c) => used.has(c.slug)).map((c) => `- [${c.name}](${url}/category/${c.slug}/): ${c.blurb}`),
    "",
    "## Languages",
    "",
    ...languages().slice(0, 15).map((l) => `- [${l.name}](${url}/language/${l.slug}/)`),
    "",
  ];
  if (latest) {
    lines.push(`## Edition of ${latest.date}`, "");
    for (const e of latest.items) lines.push(`- [${e.title} (${e.id})](${url}/repo/${e.owner}/${e.name}/): ${e.summary}`);
    lines.push("");
  }
  return new Response(lines.filter((l, i, a) => !(l === "" && a[i - 1] === "")).join("\n"), {
    headers: { "Content-Type": "text/plain; charset=utf-8" },
  });
}
