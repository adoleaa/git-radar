import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { NewsletterBlock } from "@/components/Chrome";
import { issues } from "@/lib/data";
import { prettyDate } from "@/lib/format";

type P = { params: Promise<{ issue: string }> };
type I = ReturnType<typeof issues>[number] & { slug: string };
export const dynamicParams = false;

export function generateStaticParams() {
  const l = (issues() as I[]).map((i) => ({ issue: i.slug }));
  return l.length ? l : [{ issue: "none" }];
}

export async function generateMetadata({ params }: P): Promise<Metadata> {
  const { issue } = await params;
  const i = (issues() as I[]).find((x) => x.slug === issue);
  return i ? { title: i.subject } : {};
}

/** Tiny Markdown renderer for the issue format the pipeline writes (headings, links, code, emphasis). */
function render(md: string): string {
  const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const inline = (s: string) =>
    esc(s)
      .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+|\/[^)\s]*)\)/g, '<a href="$2">$1</a>')
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*]+)\*/g, "<em>$1</em>");
  const out: string[] = [];
  let code = false;
  for (const line of md.split("\n")) {
    if (line.startsWith("```")) { out.push(code ? "</pre>" : "<pre>"); code = !code; continue; }
    if (code) { out.push(esc(line)); continue; }
    if (line.startsWith("## ")) out.push(`<h2>${inline(line.slice(3))}</h2>`);
    else if (line === "---") out.push("<hr/>");
    else if (line.trim()) out.push(`<p>${inline(line)}</p>`);
  }
  return out.join("\n");
}

export default async function IssuePage({ params }: P) {
  const { issue } = await params;
  const i = (issues() as I[]).find((x) => x.slug === issue);
  if (!i) notFound();
  return (
    <article className="mx-auto max-w-2xl">
      <p className="font-mono text-xs uppercase tracking-wider text-muted">{prettyDate(i.date)} · {i.kind === "weekly" ? "Weekly top 10" : "Daily 5"}</p>
      <h1 className="mt-1 text-2xl font-bold tracking-tight">{i.subject}</h1>
      <div className="prose-issue mt-6" dangerouslySetInnerHTML={{ __html: render(i.body) }} />
      <div className="mt-10"><NewsletterBlock compact /></div>
    </article>
  );
}
