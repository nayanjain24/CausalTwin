import Link from "next/link";
import { Metadata } from "next";
import { FloatingMenu } from "@/components/floating-menu";
import { ArrowLeft } from "lucide-react";

export const metadata: Metadata = {
  title: "Getting Started — Docs",
  description: "Run CausalTwin backend and Next.js Studio locally.",
};

export default function GettingStartedDocPage() {
  return (
    <>
      <div className="container mx-auto max-w-3xl py-14 space-y-8">
        <Link
          href="/docs"
          className="inline-flex items-center text-sm text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="mr-1.5 h-4 w-4" />
          Back to Documentation
        </Link>

        <header className="space-y-3 border-b border-slate-200 pb-6">
          <h1 className="font-serif text-4xl font-bold text-slate-900">
            Getting Started
          </h1>
          <p className="text-slate-600">
            Start both the FastAPI causal inference backend and the Next.js
            CausalTwin frontend in under two minutes.
          </p>
        </header>

        <section className="space-y-3">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            1. Start the Python Backend (Port 8000)
          </h2>
          <pre className="rounded-xl bg-slate-900 text-slate-100 p-4 text-xs overflow-x-auto">{`git clone https://github.com/nayanjain24/CausalTwin.git
cd CausalTwin
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.api.app:app --host 127.0.0.1 --port 8000 --reload`}</pre>
          <p className="text-sm text-slate-600">
            Verify the backend is live at{" "}
            <code>http://127.0.0.1:8000/health</code>.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            2. Start the Next.js Frontend &amp; Studio (Port 3000)
          </h2>
          <pre className="rounded-xl bg-slate-900 text-slate-100 p-4 text-xs overflow-x-auto">{`cd frontend
cp .env.local.example .env.local
npm install --legacy-peer-deps
npm run dev`}</pre>
          <p className="text-sm text-slate-600">
            Open <code>http://localhost:3000</code> for the public presentation
            site and <code>http://localhost:3000/studio</code> for CausalTwin
            Studio.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            3. Run Automated Verification
          </h2>
          <pre className="rounded-xl bg-slate-900 text-slate-100 p-4 text-xs overflow-x-auto">{`# Backend scientific & API test suite
.venv/bin/python -m pytest -v

# Frontend TypeScript & production build check
cd frontend && npm run typecheck && npm run build`}</pre>
        </section>
      </div>
      <FloatingMenu />
    </>
  );
}
