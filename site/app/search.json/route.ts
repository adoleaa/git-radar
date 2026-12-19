import { cardData, entries } from "@/lib/data";

export const dynamic = "force-static";

export function GET() {
  return Response.json(entries().map(cardData));
}
