import type { MetadataRoute } from "next";
import { categories, editions, entries, languages, site } from "@/lib/data";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  const used = new Set(entries().map((e) => e.category));
  const pages = ["", "/directory/", "/new/", "/categories/", "/languages/", "/newsletter/", "/about/", "/sponsor/"];
  return [
    ...pages.map((p) => ({ url: `${site.url}${p || "/"}`, changeFrequency: "daily" as const })),
    ...categories.filter((c) => used.has(c.slug)).map((c) => ({ url: `${site.url}/category/${c.slug}/` })),
    ...languages().map((l) => ({ url: `${site.url}/language/${l.slug}/` })),
    ...editions().map((d) => ({ url: `${site.url}/edition/${d.date}/`, lastModified: d.date })),
    ...entries().map((e) => ({ url: `${site.url}/repo/${e.owner}/${e.name}/`, lastModified: e.last_updated })),
  ];
}
