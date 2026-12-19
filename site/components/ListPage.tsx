import { Sidebar } from "@/components/Chrome";
import Feed from "@/components/Feed";
import type { CardData } from "@/lib/data";

export default function ListPage({ title, blurb, items, active }: { title: string; blurb?: string; items: CardData[]; active?: string }) {
  return (
    <div className="grid gap-10 lg:grid-cols-[220px_minmax(0,1fr)]">
      <div className="hidden lg:block"><div className="sticky top-20"><Sidebar active={active} /></div></div>
      <div className="min-w-0">
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {blurb && <p className="mt-1 text-muted">{blurb}</p>}
        <div className="mt-6"><Feed items={items} title="Projects" /></div>
      </div>
    </div>
  );
}
