import { ImageResponse } from "next/og";
import { SIZE, ShareCard } from "@/components/ShareCard";
import { entries, entry } from "@/lib/data";

// A route named share.png rather than Next's opengraph-image convention, because a static
// export writes that one without a file extension and Cloudflare would serve it untyped.
export const dynamic = "force-static";
export const dynamicParams = false;

export function generateStaticParams() {
  const list = entries().map((e) => ({ owner: e.owner, name: e.name }));
  return list.length ? list : [{ owner: "_", name: "_" }];
}

export async function GET(_: Request, { params }: { params: Promise<{ owner: string; name: string }> }) {
  const { owner, name } = await params;
  const e = entry(owner, name);
  return new ImageResponse(
    <ShareCard
      kicker={e?.language || "Open source"}
      title={e?.title || "Git Radar"}
      body={e?.summary || ""}
      footer={e ? `${e.id} · summary written by AI, checked against the README` : ""}
    />,
    SIZE,
  );
}
