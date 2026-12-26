/**
 * Structured data (schema.org JSON-LD) for search and AI engines.
 *
 * The same honesty rule as the prose applies: only facts the site already shows and the
 * pipeline already verified. No ratings, no review counts, no popularity figures, and no
 * author type we cannot know (a GitHub owner may be a person or an organization).
 */

type Site = { name: string; url: string; tagline: string; owner: string };
type Repo = {
  id: string; owner: string; name: string; title: string; summary: string; url: string;
  language: string | null; license: string | null; created_at?: string; last_updated?: string; gone_since?: string;
};

const base = (s: Site) => s.url.replace(/\/$/, "");

export const repoPath = (r: { owner: string; name: string }) => `/repo/${r.owner}/${r.name}/`;
export const editionPath = (date: string) => `/edition/${date}/`;

/** A licence is named only when GitHub reported a real SPDX id. */
function licenseUrl(license: string | null): string | undefined {
  if (!license || /^(NOASSERTION|NONE|OTHER)$/i.test(license)) return undefined;
  return `https://spdx.org/licenses/${license}.html`;
}

export function websiteLd(s: Site) {
  return {
    "@context": "https://schema.org",
    "@graph": [
      { "@type": "WebSite", "@id": `${base(s)}/#website`, name: s.name, url: `${base(s)}/`, description: s.tagline,
        publisher: { "@id": `${base(s)}/#org` } },
      { "@type": "Organization", "@id": `${base(s)}/#org`, name: s.name, url: `${base(s)}/`,
        logo: `${base(s)}/git-radar-icon.png`, founder: { "@type": "Person", name: s.owner } },
    ],
  };
}

export function repoLd(s: Site, r: Repo) {
  const ld: Record<string, unknown> = {
    "@context": "https://schema.org",
    "@type": "SoftwareSourceCode",
    name: r.title,
    alternateName: r.id,
    description: r.summary,
    url: `${base(s)}${repoPath(r)}`,
    isPartOf: { "@id": `${base(s)}/#website` },
  };
  if (!r.gone_since) ld.codeRepository = r.url;
  if (r.language) ld.programmingLanguage = r.language;
  const lic = licenseUrl(r.license);
  if (lic) ld.license = lic;
  if (r.created_at) ld.dateCreated = r.created_at.slice(0, 10);
  return ld;
}

export function itemListLd(s: Site, name: string, path: string, items: Repo[], date?: string) {
  const ld: Record<string, unknown> = {
    "@context": "https://schema.org",
    "@type": "ItemList",
    name,
    url: `${base(s)}${path}`,
    numberOfItems: items.length,
    itemListElement: items.map((r, i) => ({ "@type": "ListItem", position: i + 1, url: `${base(s)}${repoPath(r)}`, name: r.title })),
  };
  if (date) ld.datePublished = date;
  return ld;
}

/** JSON for a <script> tag: "<" escaped so text from a README can never close the tag. */
export function serialize(ld: unknown): string {
  return JSON.stringify(ld).replace(/</g, "\\u003c");
}
