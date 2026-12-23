import type { Metadata } from "next";
import "./globals.css";
import { Footer, Header } from "@/components/Chrome";
import SponsorTicker from "@/components/SponsorTicker";
import { themeScript } from "@/components/ThemeToggle";
import JsonLd from "@/components/JsonLd";
import { site } from "@/lib/data";
import { websiteLd } from "@/lib/jsonld";

export const metadata: Metadata = {
  metadataBase: new URL(site.url),
  title: { default: `${site.name}: trending open-source projects, scanned daily`, template: `%s · ${site.name}` },
  description: site.tagline,
  alternates: { types: { "application/rss+xml": "/feed.xml" } },
  openGraph: { siteName: site.name, type: "website" },
  twitter: { card: "summary_large_image" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
        <JsonLd data={websiteLd(site)} />
      </head>
      <body className="min-h-screen pb-12">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-card focus:px-3 focus:py-2">Skip to content</a>
        <Header />
        <main id="main" className="mx-auto max-w-6xl px-4 py-8">{children}</main>
        <Footer />
        <SponsorTicker sponsors={site.sponsors || []} />
      </body>
    </html>
  );
}
