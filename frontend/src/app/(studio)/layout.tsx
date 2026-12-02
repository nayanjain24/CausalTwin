import "@/styles/globals.css";
import { fontSans, fontSerif } from "@/lib/fonts";
import { cn } from "@/lib/utils";
import { ViewTransitionProvider } from "@/lib/providers/view-transition";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: {
    default: "CausalTwin Studio",
    template: "%s — CausalTwin Studio",
  },
  description:
    "Industrial causal AI workbench for dataset auditing, PC-Stable discovery, DAG editing, do-operator interventions, and counterfactual analysis.",
};

export default function StudioRootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body
        className={cn(
          "min-h-screen bg-slate-50 font-sans antialiased text-slate-900",
          fontSans.variable,
          fontSerif.variable
        )}
      >
        <ViewTransitionProvider>{children}</ViewTransitionProvider>
      </body>
    </html>
  );
}
