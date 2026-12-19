import Link from "next/link";
import { categories, entries } from "@/lib/data";

export const metadata = { title: "Categories" };

export default function Categories() {
  const all = entries();
  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold tracking-tight">Categories</h1>
      <ul className="mt-6 grid gap-3 sm:grid-cols-2">
        {categories.map((c) => {
          const n = all.filter((e) => e.category === c.slug).length;
          const body = (
            <>
              <div className="flex justify-between font-semibold"><span>{c.name}</span><span className="font-mono text-sm text-muted">{n}</span></div>
              <p className="mt-1 text-sm text-muted">{c.blurb}</p>
            </>
          );
          return (
            <li key={c.slug}>
              {n ? <Link href={`/category/${c.slug}/`} className="block rounded-xl border border-line bg-card p-4 hover:border-accent">{body}</Link>
                 : <div className="rounded-xl border border-line p-4 opacity-60">{body}</div>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
