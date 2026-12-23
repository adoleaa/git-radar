import { serialize } from "@/lib/jsonld";

/** Structured data for search and AI engines; see lib/jsonld.ts for what may go in it. */
export default function JsonLd({ data }: { data: unknown }) {
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: serialize(data) }} />;
}
