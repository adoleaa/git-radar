import { Sidebar } from "@/components/Chrome";
import Feed from "@/components/Feed";
import JsonLd from "@/components/JsonLd";
import { latestDate, site, type CardData } from "@/lib/data";
import { prettyDate } from "@/lib/format";
import { itemListLd } from "@/lib/jsonld";

export default function ListPage({ title, blurb, items, active, path }: { title: string; blurb?: string; items: CardData[]; active?: string; path?: string }) {
  return (
    <div className="grid gap-10 lg:grid-cols-[220px_minmax(0,1fr)]">
      {path && <JsonLd data={itemListLd(site, title, path, items.slice(0, 30))} />}
      <div className="hidden lg:block"><div className="sticky top-20"><Sidebar active={active} /></div></div>
      <div className="min-w-0">
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {blurb && <p className="mt-1 text-muted">{blurb}</p>}
        <p className="mt-2 text-sm text-muted">
          {items.length} {items.length === 1 ? "project" : "projects"} as of {prettyDate(latestDate())}, each summarised by an AI model and checked
          against its README and GitHub data.
        </p>
        <div className="mt-6"><Feed items={items} title="Projects" /></div>
      </div>
    </div>
  );
}
