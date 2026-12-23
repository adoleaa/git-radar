import type { Metadata } from "next";
import { notFound } from "next/navigation";
import ListPage from "@/components/ListPage";
import { cardData, entries, languages, slug as toSlug } from "@/lib/data";

type P = { params: Promise<{ slug: string }> };
export const dynamicParams = false;

export function generateStaticParams() {
  const l = languages().map((x) => ({ slug: x.slug }));
  return l.length ? l : [{ slug: "python" }];
}

export async function generateMetadata({ params }: P): Promise<Metadata> {
  const { slug } = await params;
  const l = languages().find((x) => x.slug === slug);
  return l ? { title: `Trending ${l.name} projects`, description: `Open-source ${l.name} projects gaining attention right now.` } : {};
}

export default async function LanguagePage({ params }: P) {
  const { slug } = await params;
  const l = languages().find((x) => x.slug === slug);
  if (!l) notFound();
  return <ListPage title={`${l.name} projects`} blurb={`Open-source ${l.name} projects gaining attention right now.`} items={entries().filter((e) => e.language && toSlug(e.language) === slug).map(cardData)} active={`lang:${slug}`} path={`/language/${slug}/`} />;
}
