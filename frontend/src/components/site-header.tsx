"use client";

import { usePathname } from "next/navigation";
import { Logo } from "@/components/logo";
import { TransitionLink } from "@/components/transition-link";
import { siteConfig } from "@/config/site";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { ArrowUpRight, FlaskConical } from "lucide-react";

export function SiteHeader() {
  const pathname = usePathname();

  return (
    <header className="relative z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur print:hidden">
      <div className="container mx-auto flex h-16 items-center justify-between gap-4">
        <TransitionLink
          href="/"
          className="flex items-center gap-2 transition-transform duration-200 hover:scale-[1.02]"
          aria-label="CausalTwin Landing Page"
        >
          <Logo size="sm" link />
          <span className="hidden lg:inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-[11px] font-medium uppercase tracking-wider text-slate-600">
            SNH-AI-01
          </span>
        </TransitionLink>

        <nav
          aria-label="Primary navigation"
          className="hidden md:flex items-center gap-1"
        >
          {siteConfig.mainNav.map((item) => {
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);
            return (
              <TransitionLink
                key={item.href}
                href={item.href}
                className={cn(
                  "rounded-md px-3 py-1.5 text-sm font-medium transition-all duration-200",
                  active
                    ? "bg-slate-900 text-white shadow-xs"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                )}
              >
                {item.title}
              </TransitionLink>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          <a
            href={siteConfig.links.github}
            target="_blank"
            rel="noopener noreferrer"
            className={cn(
              buttonVariants({ variant: "outline", size: "sm" }),
              "hidden sm:inline-flex"
            )}
          >
            GitHub
            <ArrowUpRight className="ml-1 h-3.5 w-3.5" />
          </a>
          <TransitionLink
            href="/studio"
            className={cn(buttonVariants({ size: "sm" }), "font-semibold")}
          >
            <FlaskConical className="mr-1.5 h-3.5 w-3.5" />
            Launch Studio
          </TransitionLink>
        </div>
      </div>
    </header>
  );
}
