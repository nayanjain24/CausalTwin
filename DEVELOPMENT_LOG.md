# CausalTwin — Development Log

Tracks the incremental build of the integrated CausalTwin platform (Frontpedia-based Next.js 16 public presentation website + CausalTwin Studio + FastAPI v1 adapter & SQLite persistence over the verified Python causal engine).

---

## Phase 1 — Repository Audit & Integration Strategy (Completed)

### Existing CausalTwin Backend Audit (`/Users/nayanjain/Developer/CausalTwin`)
- **Python Environment:** Python `3.12.16` (`.venv`), `69 / 69` automated pytest tests passing (`1.84s`).
- **Verified Scientific Modules (Preserved Untouched):**
  - `backend/data/schema.py`, `backend/data/generator.py` — 7-variable industrial schema & SCM-backed synthetic generator.
  - `backend/causal/graph.py`, `validation.py` — Reference 16-edge DAG (`provenance="reference"`), cycle checks, observational screening.
  - `backend/causal/independence.py`, `discovery.py` — Order-independent PC-Stable + Meek R1–R3 + optional `INDUSTRIAL_PHYSICAL_TIERS`.
  - `backend/causal/intervention.py`, `effects.py` — Authoritative `IndustrialSCM`, `do(X = x)` graph surgery, ATE, relative risk reduction, paired percentile bootstrap 95% CIs.
  - `backend/causal/counterfactual.py` — Pearl 3-step `Abduction -> Action -> Prediction` with Bayesian posterior failure abduction & boundary-censoring detection.
  - `backend/causal/diagnosis.py` — Observational vs. causal driver separation, per-machine risk decomposition, ranked intervention recommendations.
  - `backend/api/app.py`, `schemas.py` — Hardened FastAPI service (16 `/api/*` endpoints, thread-safe `SessionState`, CORS config, CSV security limits).
  - `backend/experiments/benchmarks.py`, `demos.py` — Reproducible benchmarks & 3 live industrial scenarios.

### Frontpedia Reference Audit (`https://github.com/outstatic/frontpedia`)
- **Stack:** Next.js `16.2.11`, React `19.2.4`, TypeScript `5.9.3`, Tailwind CSS `4.2.1`, Outstatic CMS, `lucide-react`, `@base-ui/react`, `zod`.
- **Preserved Design System & License:**
  - Retained original MIT `LICENSE.md` (Copyright 2026 — Andre Vitorio).
  - Preserved `src/styles/globals.css` design tokens, `Lato` + `Libre Baskerville` typography (`src/lib/fonts.ts`), signature arched `Background` component, `FloatingMenu` bottom dock, `Logo`, `ui/*` primitives, and Outstatic CMS routes (`(cms)/outstatic`, `api/outstatic`).
- **Added Frontend Dependencies:** `recharts` (telemetry & intervention charts) and `@xyflow/react` (interactive causal graph builder).

### Integration Strategy
1. Add a clean `/api/v1/*` adapter router (`backend/api/v1.py`) + SQLite persistence (`backend/api/store.py`) mounted onto `backend/api/app.py` without breaking any existing `/api/*` routes or tests.
2. Adapt Frontpedia in `frontend/` into both the public presentation website (`src/app/(web)/`) and **CausalTwin Studio** (`src/app/(studio)/studio/`) backed by a typed TypeScript API client (`src/lib/causaltwin-api.ts`).


---

## Phase 2 — Public Presentation Website (`frontend/src/app/(web)/`) (Completed)
- **Branding & Configuration:**
  - Updated `frontend/env.mjs` and `frontend/.env.local.example` with `NEXT_PUBLIC_CAUSALTWIN_API_URL`.
  - Updated `frontend/src/config/site.ts`, `frontend/src/components/logo.tsx` (editorial serif + causal-node mark), `frontend/src/components/floating-menu.tsx`, `frontend/src/components/site-header.tsx`, and `frontend/src/app/(web)/layout.tsx`.
  - Preserved Frontpedia MIT `LICENSE.md`, `Lato` + `Libre Baskerville` typography, arched `Background` component, and Outstatic CMS routes (`(cms)/outstatic`, `[...slug]`).
- **Public Routes Built:**
  - `/` (`frontend/src/app/(web)/page.tsx` + `frontend/src/components/home-interactive-preview.tsx`): Full 15-section editorial presentation with interactive 7-variable, 16-edge reference DAG inspector and live `do(lubrication_level)` sandbox matching `backend/causal/intervention.py`, plus verified benchmark metrics.
  - `/methodology` (`frontend/src/app/(web)/methodology/page.tsx`): Exact 7-variable SCM equations, PC-Stable CPDAG discovery, Pearl `do()` graph surgery, and Abduction → Action → Prediction counterfactuals.
  - `/architecture` (`frontend/src/app/(web)/architecture/page.tsx`): Full-stack architecture blueprint.
  - `/docs`, `/docs/getting-started`, `/docs/data-format`, `/docs/causal-models`, `/docs/api`: Complete documentation hub matching the canonical 7-column schema and `/api/v1/*` contract.
  - `/demo` (`frontend/src/app/(web)/demo/page.tsx`): Live 4-stage interactive demo executing real FastAPI calls (dataset generation → PC-Stable discovery → `do()` intervention → unit counterfactual).

---

## Phase 3 & 4 — Backend `/api/v1/*` Persistence & Typed Frontend Client (Completed)
- **Backend Persistence & Versioned API:**
  - `backend/api/store.py` (`CausalTwinStore` thread-safe SQLite store, configurable via `CAUSALTWIN_DB_PATH`).
  - `backend/api/v1.py` (`build_v1_router(store)`) mounted on `backend/api/app.py` without altering existing `/api/*` endpoints.
  - `tests/test_api_v1.py` covering full persistent v1 workflow.
- **Typed Frontend API Client & Visualizations:**
  - `frontend/src/lib/causaltwin-api.ts`: Strongly typed client for `/health` and all `/api/v1/*` routes with `localStorage` API URL override.
  - `frontend/src/components/causaltwin/causal-graph.tsx`: Interactive `@xyflow/react` DAG canvas supporting Reference SCM, PC-Stable Discovered CPDAG (blue directed vs. amber dashed undirected edges), and Custom Editable mode with cycle detection (`hasDirectedCycle`).
  - `frontend/src/components/causaltwin/telemetry-chart.tsx`: Recharts visualizations (`HealthTierBarChart`, `InterventionComparisonChart`, `CounterfactualComparisonChart`).
  - `frontend/src/components/causaltwin/report-view.tsx`: 14-section auditable investigation report with Print/PDF (`window.print()`), JSON export, and Markdown export.

---

## Phase 5 & 6 — CausalTwin Studio (`frontend/src/app/(studio)/studio/`) (Completed)
- `src/app/(studio)/layout.tsx` & `studio/layout.tsx`: Responsive Studio sidebar + live `/health` status pill.
- `/studio`: Overview dashboard with live SQLite store counts, recent datasets, and recent investigations.
- `/studio/datasets`: Synthetic SCM dataset generator, CSV upload + pre-ingestion validation audit + custom column mapping, sensor stats, and risk-tier chart.
- `/studio/investigations`, `/studio/investigations/new`, `/studio/investigations/[id]`: Launch & inspect PC-Stable investigations with Reference vs. Discovered DAG toggle, observational vs. structural driver evidence table, and ranked interventions.
- `/studio/causal-models`: Interactive `@xyflow/react` DAG builder with drag-to-connect, click-to-delete, cycle detection, and SQLite save/load (`/api/v1/models`).
- `/studio/interventions`: Multi-lever `do()` fleet simulator (with 95% bootstrap CIs & observational confounding contrast) + unit-level Pearl counterfactual analyzer.
- `/studio/reports`: 14-section report viewer with PDF Print, JSON, and Markdown export.
- `/studio/settings`: Configurable FastAPI base URL and live `/health` diagnostics.

---

## Phase 7 & 8 — Verification & Build Results (Completed)
- **Backend Tests (`.venv/bin/python -m pytest -q`):** `70 passed, 0 failed` (`1.93s`).
- **Frontend TypeScript (`cd frontend && npm run typecheck`):** Passed with `0` errors.
- **Frontend Production Build (`cd frontend && npm run build`):** Compiled cleanly with Turbopack (`4.2s`, `31/31` static pages generated; peer packages `next-themes`, `react-is`, `shiki` installed).
- **Live End-to-End Smoke Verification:** Started live `uvicorn backend.api.app:app` (port `8000`) and `next start` (port `3000`):
  - All `17 / 17` Next.js public & Studio routes returned `HTTP 200`.
  - Full live `/api/v1/*` workflow passed with `Origin: http://localhost:3000` (`POST /api/v1/datasets` → `POST /api/v1/analyses` → `POST /api/v1/analyses/{id}/interventions` → `POST /api/v1/analyses/{id}/counterfactuals` → `GET /api/v1/analyses/{id}/report`).

### Known Limitations & Next Recommendations
- Chrome DevTools remote debugging (`DevToolsActivePort`) was unavailable on the local machine; visual verification was covered via production build, static generation, and live HTTP 200 route checks.
- Real-world plant deployments require validating causal sufficiency (no unmeasured confounders) and calibrating SCM structural equations to asset-specific physics.
