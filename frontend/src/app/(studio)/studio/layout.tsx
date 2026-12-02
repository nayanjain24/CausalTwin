"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Logo } from "@/components/logo";
import { PageTransition } from "@/components/page-transition";
import { TransitionLink } from "@/components/transition-link";
import { causalTwinApi, type HealthResponse } from "@/lib/causaltwin-api";
import { cn } from "@/lib/utils";
import {
  Activity,
  ArrowLeft,
  Database,
  FileText,
  GitBranch,
  LayoutDashboard,
  Search,
  Settings,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/studio", label: "Overview", icon: LayoutDashboard, exact: true },
  { href: "/studio/datasets", label: "Datasets", icon: Database },
  { href: "/studio/investigations", label: "Investigations", icon: Search },
  { href: "/studio/causal-models", label: "Causal Models", icon: GitBranch },
  { href: "/studio/interventions", label: "Interventions & CF", icon: Activity },
  { href: "/studio/reports", label: "Reports", icon: FileText },
  { href: "/studio/settings", label: "Settings", icon: Settings },
];

export default function StudioShellLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let active = true;
    causalTwinApi
      .health()
      .then((res) => {
        if (!active) return;
        setHealth(res);
        setOffline(false);
      })
      .catch(() => {
        if (!active) return;
        setHealth(null);
        setOffline(true);
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Sidebar */}
      <aside className="w-full lg:w-64 shrink-0 border-b lg:border-b-0 lg:border-r border-slate-200 bg-white flex flex-col justify-between print:hidden">
        <div className="p-5 space-y-6">
          <div className="flex items-center justify-between">
            <Link
              href="/"
              title="Back to CausalTwin Landing Page"
              className="flex items-center gap-2 transition-transform duration-200 hover:scale-[1.02]"
            >
              <Logo size="sm" link />
            </Link>
            <Link
              href="/studio"
              className="rounded bg-slate-900 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-white hover:bg-slate-700 transition-colors"
            >
              Studio
            </Link>
          </div>

          <nav aria-label="Studio navigation" className="space-y-1">
            {NAV_ITEMS.map(({ href, label, icon: Icon, exact }) => {
              const active = exact
                ? pathname === href
                : pathname.startsWith(href);
              return (
                <TransitionLink
                  key={href}
                  href={href}
                  className={cn(
                    "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-all duration-200",
                    active
                      ? "bg-slate-900 text-white shadow-xs"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{label}</span>
                </TransitionLink>
              );
            })}
          </nav>
        </div>

        <div className="p-4 border-t border-slate-200 space-y-3">
          <div
            className={cn(
              "rounded-lg border px-3 py-2 text-xs flex items-center justify-between",
              offline
                ? "border-red-200 bg-red-50 text-red-900"
                : health
                  ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                  : "border-slate-200 bg-slate-50 text-slate-600"
            )}
          >
            <span className="font-medium">
              {offline
                ? "API Offline"
                : health
                  ? `API v${health.version}`
                  : "Checking API..."}
            </span>
            <span
              className={cn(
                "h-2 w-2 rounded-full",
                offline
                  ? "bg-red-500"
                  : health
                    ? "bg-emerald-500"
                    : "bg-slate-400"
              )}
            />
          </div>
          <Link
            href="/"
            className="flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-slate-900 px-1"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Public Site
          </Link>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 min-w-0 p-5 md:p-8 lg:p-10 max-w-7xl mx-auto w-full">
        <PageTransition>{children}</PageTransition>
      </main>
    </div>
  );
}
