import "@/styles/globals.css";
import { Analytics } from "@/components/analytics";
import { siteConfig } from "@/config/site";
import { fontSans, fontSerif } from "@/lib/fonts";
import { cn } from "@/lib/utils";
import { Metadata, Viewport } from "next";
import { Providers } from "@/lib/providers";
import Link from "next/link";
import { SiteHeader } from "@/components/site-header";
import { Logo } from "@/components/logo";
import { PageTransition } from "@/components/page-transition";

interface RootLayoutProps {
  children: React.ReactNode;
}

export const metadata: Metadata = {
  metadataBase: new URL(siteConfig.url),
  applicationName: siteConfig.name,
  title: {
    default: `${siteConfig.name} — ${siteConfig.tagline}`,
    template: `%s — ${siteConfig.name}`,
  },
  description: siteConfig.description,
  keywords: siteConfig.keywords,
  authors: [
    {
      name: siteConfig.creator.name,
      url: siteConfig.creator.url,
    },
  ],
  creator: siteConfig.creator.name,
  publisher: siteConfig.name,
  alternates: {
    canonical: "/",
  },
  robots: {
    index: true,
    follow: true,
  },
  icons: {
    icon: "/favicon/favicon.ico",
    shortcut: "/favicon/favicon-16x16.png",
    apple: "/favicon/apple-touch-icon.png",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  viewportFit: "cover",
};

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="en">
      <head>
        <Analytics />
      </head>
      <body
        className={cn(
          "min-h-screen bg-background font-sans antialiased text-slate-900",
          fontSans.variable,
          fontSerif.variable
        )}
      >
        <Providers>
          <SiteHeader />
          <main className="relative overflow-x-clip">
            <PageTransition>{children}</PageTransition>
            <footer className="mt-24 border-t border-slate-200 bg-slate-100 rounded-t-2xl pb-28 md:pb-24 pt-14 print:hidden">
              <div className="container mx-auto grid gap-10 md:grid-cols-4">
                <div className="md:col-span-2 space-y-3">
                  <Link href="/" aria-label="CausalTwin Landing Page">
                    <Logo size="sm" link />
                  </Link>
                  <p className="text-sm text-slate-600 max-w-md leading-relaxed">
                    Industrial causal AI platform for root-cause discovery,
                    structural causal modeling, do-operator intervention
                    simulation, and unit-level counterfactual analysis. Built
                    for SpectoV SNH&apos;26 (SNH-AI-01).
                  </p>
                  <p className="text-xs text-slate-500">
                    Presentation shell adapted from{" "}
                    <a
                      href="https://github.com/outstatic/frontpedia"
                      target="_blank"
                      rel="noopener noreferrer"
                      className="underline hover:text-slate-900"
                    >
                      Frontpedia
                    </a>{" "}
                    (MIT License).
                  </p>
                </div>
                <div className="space-y-2 text-sm">
                  <p className="font-semibold text-slate-900">Product</p>
                  <ul className="space-y-1.5 text-slate-600">
                    <li>
                      <Link href="/studio" className="hover:text-slate-900">
                        CausalTwin Studio
                      </Link>
                    </li>
                    <li>
                      <Link href="/demo" className="hover:text-slate-900">
                        Interactive Demo
                      </Link>
                    </li>
                    <li>
                      <Link href="/methodology" className="hover:text-slate-900">
                        Causal Methodology
                      </Link>
                    </li>
                    <li>
                      <Link href="/architecture" className="hover:text-slate-900">
                        System Architecture
                      </Link>
                    </li>
                  </ul>
                </div>
                <div className="space-y-2 text-sm">
                  <p className="font-semibold text-slate-900">Documentation</p>
                  <ul className="space-y-1.5 text-slate-600">
                    <li>
                      <Link
                        href="/docs/getting-started"
                        className="hover:text-slate-900"
                      >
                        Getting Started
                      </Link>
                    </li>
                    <li>
                      <Link
                        href="/docs/data-format"
                        className="hover:text-slate-900"
                      >
                        Data Format
                      </Link>
                    </li>
                    <li>
                      <Link
                        href="/docs/causal-models"
                        className="hover:text-slate-900"
                      >
                        Causal Models
                      </Link>
                    </li>
                    <li>
                      <Link href="/docs/api" className="hover:text-slate-900">
                        REST API Reference
                      </Link>
                    </li>
                  </ul>
                </div>
              </div>
            </footer>
          </main>
        </Providers>
      </body>
    </html>
  );
}
