import Link from "next/link";
import RepoCard from "@/components/RepoCard";
import { Sidebar } from "@/components/Chrome";
import { cardData, days, entries } from "@/lib/data";
import { prettyDate } from "@/lib/format";

export const metadata = { title: "New by day", description: "Every project Git Radar added, day by day." };

export default function NewByDay() {
  const byId = new Map(entries().map((e) => [e.id, e]));
  return (
    <div className="grid gap-10 lg:grid-cols-[220px_minmax(0,1fr)]">
      <div className="hidden lg:block"><div className="sticky top-20"><Sidebar active="new" /></div></div>
      <div className="min-w-0 space-y-10">
        <h1 className="text-2xl font-bold tracking-tight">New by day</h1>
        {days().slice(0, 30).map((d) => {
          const items = d.ids.map((id) => byId.get(id)).filter(Boolean);
          if (!items.length) return null;
          return (
            <section key={d.date}>
              <h2 className="mb-3 font-mono text-sm uppercase tracking-wider text-muted"><Link href={`/edition/${d.date}/`} className="hover:text-accent">{prettyDate(d.date)}</Link> · {items.length} new</h2>
              <div className="grid gap-3">{items.map((e) => <RepoCard key={e!.id} e={cardData(e!)} />)}</div>
            </section>
          );
        })}
      </div>
    </div>
  );
}
