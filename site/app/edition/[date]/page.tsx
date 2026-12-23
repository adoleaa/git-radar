import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { NewsletterBlock } from "@/components/Chrome";
import JsonLd from "@/components/JsonLd";
import RepoCard from "@/components/RepoCard";
import { cardData, editions, site } from "@/lib/data";
import { prettyDate } from "@/lib/format";
import { editionPath, itemListLd } from "@/lib/jsonld";

type P = { params: Promise<{ date: string }> };

export const dynamicParams = false;
export function generateStaticParams() {
  const list = editions().map((d) => ({ date: d.date }));
  // A static export needs at least one path; an unknown date renders the not-found page.
  return list.length ? list : [{ date: "none" }];
}

export async function generateMetadata({ params }: P): Promise<Metadata> {
  const { date } = await params;
  const ed = editions().find((d) => d.date === date);
  if (!ed) return {};
  return {
    title: `Edition of ${prettyDate(date)}`,
    description: `The ${ed.items.length} open-source projects ${site.name} added on ${prettyDate(date)}, each summarised by an AI model and checked against its README and GitHub data.`,
    alternates: { canonical: editionPath(date) },
    openGraph: { siteName: site.name, type: "article", url: editionPath(date), images: [{ url: `${editionPath(date)}share.png`, width: 1200, height: 630 }] },
    twitter: { card: "summary_large_image", images: [`${editionPath(date)}share.png`] },
  };
}

export default async function EditionPage({ params }: P) {
  const { date } = await params;
  const all = editions();
  const i = all.findIndex((d) => d.date === date);
  if (i < 0) notFound();
  const ed = all[i];
  const newer = all[i - 1];
  const older = all[i + 1];
  const n = ed.items.length;
  return (
    <article className="mx-auto max-w-3xl">
      <JsonLd data={itemListLd(site, `${site.name} edition of ${prettyDate(date)}`, editionPath(date), ed.items, date)} />
      <nav className="mb-4 text-sm text-muted">
        <Link href="/new/" className="hover:text-ink">New by day</Link> / {prettyDate(date)}
      </nav>
      <h1 className="text-2xl font-bold tracking-tight">{site.name} edition of {prettyDate(date)}</h1>
      <p className="mt-2 text-muted">
        {n} open-source {n === 1 ? "project" : "projects"} {site.name} added on {prettyDate(date)}. Each summary is written by an AI model,
        named on the project&apos;s page, and checked against its README and live GitHub data before it is published.{" "}
        <Link href="/about/" className="text-accent hover:underline">How it works</Link>.
      </p>
      <div className="mt-6 grid gap-3">{ed.items.map((e) => <RepoCard key={e.id} e={cardData(e)} />)}</div>
      <nav className="mt-8 flex justify-between gap-4 text-sm">
        {older ? <Link href={editionPath(older.date)} className="text-accent hover:underline">← {prettyDate(older.date)}</Link> : <span />}
        {newer ? <Link href={editionPath(newer.date)} className="text-accent hover:underline">{prettyDate(newer.date)} →</Link> : <span />}
      </nav>
      <div className="mt-10"><NewsletterBlock /></div>
    </article>
  );
}
