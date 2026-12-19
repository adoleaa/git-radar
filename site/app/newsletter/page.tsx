import Link from "next/link";
import { NewsletterBlock } from "@/components/Chrome";
import { issues } from "@/lib/data";
import { prettyDate } from "@/lib/format";

export const metadata = { title: "The Daily 5 newsletter", description: "Five trending open-source projects every morning, and the top 10 of the week on Mondays." };

export default function Newsletter() {
  const list = issues() as (ReturnType<typeof issues>[number] & { slug: string })[];
  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-bold tracking-tight">The Daily 5</h1>
      <p className="mt-2 text-muted">Every morning: five open-source projects developers started paying attention to, with a one-line summary and how to try each one. On Mondays: the top 10 of the week.</p>
      <div className="mt-6"><NewsletterBlock /></div>
      <h2 className="mt-10 text-lg font-semibold">Archive</h2>
      {list.length === 0 ? (
        <p className="mt-2 text-sm text-muted">The first issue goes out after the first daily scan.</p>
      ) : (
        <ul className="mt-3 divide-y divide-line">
          {list.map((i) => (
            <li key={i.slug} className="py-3">
              <Link href={`/newsletter/${i.slug}/`} className="font-medium hover:underline">{i.subject}</Link>
              <div className="font-mono text-xs text-muted">{prettyDate(i.date)} · {i.kind === "weekly" ? "Weekly top 10" : "Daily 5"}</div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
