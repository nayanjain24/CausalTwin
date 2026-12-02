"use client";
import Link from "next/link";
import { Logo } from "./logo";
import { buttonVariants } from "@/components/ui/button";
import { TransitionLink } from "@/components/transition-link";
import { cn } from "@/lib/utils";
import {
  ArrowUpRight,
  BookOpen,
  FlaskConical,
  GitBranch,
  Play,
} from "lucide-react";

type FloatingMenuProps = {
  url?: string;
};

export const FloatingMenu = ({ url }: FloatingMenuProps) => {
  return (
    <div className="left-1/2 -translate-x-1/2 w-full md:max-w-2xl fixed bottom-0 md:bottom-5 px-2 md:px-0 z-30 print:hidden">
      <div className="bg-slate-100/95 backdrop-blur border-2 border-slate-900 p-2 rounded-lg flex items-center justify-between gap-2 shadow-xl">
        <TransitionLink
          href="/"
          className={cn(buttonVariants({ size: "sm" }), "px-3")}
          aria-label="CausalTwin Home"
        >
          <Logo short color="white" className="text-base md:text-base" />
        </TransitionLink>

        <div className="flex items-center gap-1.5 md:gap-2 overflow-x-auto">
          <TransitionLink
            href="/methodology"
            className={cn(buttonVariants({ variant: "outline", size: "sm" }), "bg-white")}
          >
            <GitBranch aria-hidden="true" className="h-4 w-4 md:mr-1.5" />
            <span className="sr-only md:not-sr-only">Methodology</span>
          </TransitionLink>
          <TransitionLink
            href="/docs"
            className={cn(buttonVariants({ variant: "outline", size: "sm" }), "bg-white")}
          >
            <BookOpen aria-hidden="true" className="h-4 w-4 md:mr-1.5" />
            <span className="sr-only md:not-sr-only">Docs</span>
          </TransitionLink>
          <TransitionLink
            href="/demo"
            className={cn(buttonVariants({ variant: "outline", size: "sm" }), "bg-white")}
          >
            <Play aria-hidden="true" className="h-4 w-4 md:mr-1.5" />
            <span className="sr-only md:not-sr-only">Demo</span>
          </TransitionLink>
          <TransitionLink
            href="/studio"
            className={cn(buttonVariants({ size: "sm" }), "font-semibold")}
          >
            <FlaskConical aria-hidden="true" className="h-4 w-4 md:mr-1.5" />
            <span>Launch Studio</span>
          </TransitionLink>
          {url ? (
            <Link
              className={buttonVariants({ variant: "outline", size: "sm" })}
              href={url}
              target="_blank"
              rel="noopener noreferrer"
            >
              <ArrowUpRight aria-hidden="true" className="h-4 w-4" />
              <span className="sr-only">Visit site</span>
            </Link>
          ) : null}
        </div>
      </div>
    </div>
  );
};
