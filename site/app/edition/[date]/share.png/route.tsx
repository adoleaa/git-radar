import { ImageResponse } from "next/og";
import { SIZE, ShareCard } from "@/components/ShareCard";
import { editions } from "@/lib/data";
import { prettyDate } from "@/lib/format";

export const dynamic = "force-static";
export const dynamicParams = false;

export function generateStaticParams() {
  const list = editions().map((d) => ({ date: d.date }));
  return list.length ? list : [{ date: "none" }];
}

export async function GET(_: Request, { params }: { params: Promise<{ date: string }> }) {
  const { date } = await params;
  const ed = editions().find((d) => d.date === date);
  const n = ed?.items.length || 0;
  const lines = (ed?.items || []).slice(0, 3).map((e) => e.id);
  if (n > 3) lines.push(`and ${n - 3} more`);
  return new ImageResponse(
    <ShareCard
      kicker="Daily edition"
      title={ed ? prettyDate(date) : "Git Radar"}
      lines={lines}
      footer={`${n} open-source ${n === 1 ? "project" : "projects"} · summaries written by AI, fact-checked`}
    />,
    SIZE,
  );
}
