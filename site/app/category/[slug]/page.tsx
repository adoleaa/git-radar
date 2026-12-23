import type { Metadata } from "next";
import { notFound } from "next/navigation";
import ListPage from "@/components/ListPage";
import { cardData, categories, entries } from "@/lib/data";

type P = { params: Promise<{ slug: string }> };
export const dynamicParams = false;

export function generateStaticParams() {
  const used = new Set(entries().map((e) => e.category));
  const list = categories.filter((c) => used.has(c.slug)).map((c) => ({ slug: c.slug }));
  return list.length ? list : [{ slug: categories[0]?.slug || "other" }];
}

export async function generateMetadata({ params }: P): Promise<Metadata> {
  const { slug } = await params;
  const c = categories.find((x) => x.slug === slug);
  return c ? { title: `Trending ${c.name} projects`, description: c.blurb } : {};
}

export default async function CategoryPage({ params }: P) {
  const { slug } = await params;
  const c = categories.find((x) => x.slug === slug);
  if (!c) notFound();
  return <ListPage title={c.name} blurb={c.blurb} items={entries().filter((e) => e.category === slug).map(cardData)} active={`cat:${slug}`} path={`/category/${slug}/`} />;
}
