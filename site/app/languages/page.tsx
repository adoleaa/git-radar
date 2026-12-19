import Link from "next/link";
import { langColor } from "@/components/LangBadge";
import { languages } from "@/lib/data";

export const metadata = { title: "Languages" };

export default function Languages() {
  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold tracking-tight">Languages</h1>
      <ul className="mt-6 grid gap-2 sm:grid-cols-3">
        {languages().map((l) => (
          <li key={l.slug}>
            <Link href={`/language/${l.slug}/`} className="flex items-center justify-between rounded-lg border border-line bg-card px-3 py-2 hover:border-accent">
              <span className="flex items-center gap-2"><i className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: langColor(l.name) }} />{l.name}</span>
              <span className="font-mono text-sm text-muted">{l.count}</span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
