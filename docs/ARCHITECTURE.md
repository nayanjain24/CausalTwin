# CausalTwin — System Architecture

**Project:** CausalTwin (`SpectoV SNH'26 — SNH-AI-01`)  
**Stack:** Python 3.12 · NumPy · Pandas · SciPy · NetworkX · FastAPI · Pydantic · Uvicorn · HTML/CSS/JS · Plotly.js

---

## 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph UI["Operator Dashboard (dashboard/)"]
        HTML["index.html + styles.css"]
        JS["app.js (Fetch API + Plotly.js)"]
        VIEWS["7 Views: Overview | Data | Causal Graph | Diagnosis | Interventions | Counterfactuals | Recommendations"]
        HTML --- JS --- VIEWS
    end

    subgraph API["FastAPI Service Layer (backend/api/)"]
        ROUTES["REST Endpoints (/api/*) + Static Host (/)"]
        SCHEMAS["Pydantic v2 Schemas (schemas.py)"]
        STATE["In-Memory SessionState (active DataFrame & timestamps)"]
        ROUTES --- SCHEMAS
        ROUTES --- STATE
    end

    subgraph DATA["Data & Schema Layer (backend/data/)"]
        SCHEMA["schema.py (DATASET_SCHEMA, validate_dataset)"]
        GEN["generator.py (generate_industrial_dataset)"]
        GEN --> SCHEMA
    end

    subgraph CAUSAL["Causal Inference Engine (backend/causal/)"]
        GRAPH["graph.py (CausalGraph, Reference DAG)"]
        VAL["validation.py (DAG checks, observational screening)"]
        IND["independence.py (Spearman/Pearson Fisher-Z)"]
        DISC["discovery.py (PC-Stable + Meek R1-R3)"]
        SCM["intervention.py (IndustrialSCM, do-operator, ExogenousState)"]
        EFF["effects.py (ATE, RR%, Paired Bootstrap CIs)"]
        CF["counterfactual.py (Pearl Abduction -> Action -> Prediction)"]
        DIAG["diagnosis.py (Driver Evidence, Machine Risk, Recommendations)"]

        DISC --> IND
        DISC --> GRAPH
        DISC --> VAL
        SCM --> GRAPH
        SCM --> SCHEMA
        GEN --> SCM
        EFF --> SCM
        CF --> SCM
        DIAG --> SCM
        DIAG --> EFF
        DIAG --> VAL
        DIAG --> CF
    end

    subgraph EXP["Benchmarks & Demos (backend/experiments/)"]
        BENCH["benchmarks.py (Discovery, CI Coverage, CF, Prediction, Perf)"]
        DEMO["demos.py (3 Live Industrial Scenarios)"]
        BENCH --> CAUSAL
        BENCH --> API
        DEMO --> CAUSAL
    end

    JS <-->|HTTP / JSON| ROUTES
    ROUTES --> DATA
    ROUTES --> CAUSAL
```

---

## 2. Component Responsibilities

| Package / Module | Responsibility |
| :--- | :--- |
| `backend/data/schema.py` | Authoritative 7-column industrial schema (`DATASET_SCHEMA`), physical bounds, shared defaults, and `validate_dataset()` (rejects missing/extra columns, NaN/inf, boolean columns, out-of-range values, and non-binary `failure`). |
| `backend/data/generator.py` | Reproducible synthetic dataset generator that delegates directly to `sample_exogenous_state()` and `IndustrialSCM.simulate()` to maintain a single source of truth for the SCM. |
| `backend/causal/graph.py` | `CausalGraph` DAG wrapper over `networkx.DiGraph` with cycle detection/rollback, topological ordering, ancestor/descendant queries, provenance tagging (`reference` vs. `estimated`), and variable explanations. |
| `backend/causal/validation.py` | Structural DAG validation, graph comparison (`compare_to_reference_graph`), honest observational partial-correlation screening (`assess_observational_structure`), and ground-truth consistency checks. |
| `backend/causal/independence.py` | Precomputed correlation-matrix Spearman/Pearson Fisher-Z conditional independence tests with ill-conditioning (`cond > 1e12`) pseudoinverse guards. |
| `backend/causal/discovery.py` | Order-independent PC-Stable skeleton discovery, v-structure orientation, Meek rules (R1–R3), explicit uncertain/conflicted edge tracking, and post-hoc evaluation against a reference DAG. |
| `backend/causal/intervention.py` | `IndustrialSCM` reference structural equations, `sample_exogenous_state()` common random numbers, `do(X = x)` graph surgery (`mutilated_graph`), and strict intervention validation. |
| `backend/causal/effects.py` | Paired baseline vs. interventional ATE, relative risk reduction %, paired percentile bootstrap CIs, multi-scenario comparison, and observational conditioning contrast. |
| `backend/causal/counterfactual.py` | Unit-level Pearl 3-step counterfactual engine (`Abduction -> Action -> Prediction`) with analytical continuous noise inversion, Bayesian posterior failure-noise sampling, boundary-censoring detection, and 95% MC uncertainty intervals. |
| `backend/causal/diagnosis.py` | Dataset-level driver analysis (separating observational correlations from reference-SCM causal roles), per-machine structural log-odds decomposition, high-risk alerts, and ranked intervention recommendations. |
| `backend/api/app.py`, `schemas.py` | FastAPI REST service, Pydantic v2 input validation, CORS middleware, in-memory `SessionState`, and static hosting of `dashboard/` at `/`. |
| `dashboard/` | Dark industrial analytics SPA (`index.html`, `styles.css`, `app.js`) using Plotly.js for interactive causal graphs, CI bar charts, diagnosis charts, and counterfactual tables. |
| `backend/experiments/` | Reproducible benchmark suite (`benchmarks.py`) and 3 live demonstration scenarios (`demos.py`). |

---

## 3. Data Flow & Causal Inference Pipeline

1. **Ingestion & Validation:** Synthetic data (`POST /api/data/generate`) or uploaded CSV (`POST /api/data/upload`) is validated by `validate_dataset()` and stored in `app.state.session.df`.
2. **Reference vs. Discovered Structure:**
   - `GET /api/graph/reference` returns the documented 7-node, 16-edge DAG (`provenance="reference"`) plus empirical consistency metrics when a dataset is active.
   - `POST /api/graph/discover` runs PC-Stable strictly on the active DataFrame (`provenance="estimated"`), returning directed, undirected, uncertain, and conflicted edges along with post-hoc evaluation metrics.
3. **Failure Diagnosis:** `GET /api/diagnosis` and `GET /api/diagnosis/machine/{row_index}` compute observational Spearman/partial correlations alongside reference-SCM causal roles and per-machine log-odds contributions.
4. **Interventional Simulation:** `POST /api/interventions/simulate` and `POST /api/interventions/compare` draw shared `ExogenousState`, execute `IndustrialSCM.simulate()` for baseline and `do(X = x)`, compute paired bootstrap 95% CIs, and (for single levers) compute observational conditioning contrast.
5. **Counterfactual Reasoning:** `POST /api/counterfactual` retrieves the selected machine observation, abducts continuous & posterior binary noise, applies `do(X = x)`, and returns factual vs. counterfactual states with 95% MC CIs.

---

## 4. API Architecture Summary

| Endpoint | Method | Purpose |
| :--- | :---: | :--- |
| `/api/health` | `GET` | Live API version, dataset status, and analysis timestamps |
| `/api/schema` | `GET` | Variable schema, physical bounds, units, and intervenable flags |
| `/api/overview` | `GET` | Fleet KPIs, health tiers, sensor means, and top high-risk alerts |
| `/api/data/generate` | `POST` | Generate & validate synthetic dataset from `IndustrialSCM` |
| `/api/data/upload` | `POST` | Parse & validate uploaded CSV dataset |
| `/api/data/preview` | `GET` | Paginated observation table with optional `only_failures` filter |
| `/api/graph/reference` | `GET` | Documented reference DAG (`provenance="reference"`) |
| `/api/graph/discover` | `POST` | PC-Stable observational CPDAG (`provenance="estimated"`) |
| `/api/diagnosis` | `GET` | Observational vs. causal failure drivers & high-risk alerts |
| `/api/diagnosis/machine/{row_index}` | `GET` | Single-machine structural log-odds risk decomposition |
| `/api/interventions/simulate` | `POST` | Single/multi-variable `do(X = x)` ATE, RR%, 95% CIs, obs. contrast |
| `/api/interventions/compare` | `POST` | Side-by-side multi-scenario intervention comparison |
| `/api/counterfactual` | `POST` | Unit-level Pearl 3-step counterfactual query |
| `/api/recommendations` | `POST` | Ranked supported interventions with CIs and operational caveats |

---

## 5. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| Core Runtime | Python `3.12` |
| Scientific Computing | `numpy`, `pandas`, `scipy`, `networkx` |
| API & Validation | `fastapi`, `uvicorn`, `pydantic` v2 |
| Frontend & Visualization | Vanilla HTML5 / CSS3 / ES6 JavaScript, `Plotly.js` (`2.35.2`) |
| Verification & Testing | `pytest` (64 automated unit, integration, API, robustness, and benchmark tests) |
