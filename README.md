# CausalTwin

**Industrial Causal Failure Analysis System**  
*SpectoV SNH'26 — Challenge SNH-AI-01: AI That Discovers Why a System Is Failing*

---

## Overview

**CausalTwin** is an end-to-end industrial causal failure analysis system designed to move beyond correlation-based predictive maintenance toward root-cause identification, observational causal structure discovery, `do`-operator intervention simulation, and unit-level counterfactual reasoning.

By separating observational correlation from causal inference across all three rungs of Pearl's Causal Hierarchy—**Association/Discovery**, **Intervention (`do(X = x)`)**, and **Counterfactuals (`Abduction → Action → Prediction`)**—CausalTwin helps engineers investigate *why* rotating equipment fails and *which interventions* measurably reduce failure risk with quantified uncertainty.

---

## Architecture

```mermaid
flowchart LR
    UI["Interactive Dashboard<br/>(HTML/CSS/JS + Plotly.js)"] <-->|REST / JSON| API["FastAPI Service Layer<br/>(backend/api)"]
    API --> DATA["Data & Schema Layer<br/>(backend/data)"]
    API --> CAUSAL["Causal Engine<br/>(backend/causal)"]
    CAUSAL --> DISC["PC-Stable Discovery<br/>+ Meek R1-R3"]
    CAUSAL --> SCM["IndustrialSCM<br/>do(X=x) + Bootstrap CIs"]
    CAUSAL --> CF["Pearl 3-Step<br/>Counterfactuals"]
    CAUSAL --> DIAG["Failure Diagnosis<br/>& Recommendations"]
    EXP["Benchmarks & Demos<br/>(backend/experiments)"] --> CAUSAL
```

Full component diagrams, data flows, and API specs are documented in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Key Features

- **Authoritative Synthetic Industrial SCM & Schema Validation (`backend/data`):** 7-variable nonlinear industrial failure model (`machine_age`, `maintenance_quality`, `operating_pressure`, `lubrication_level`, `vibration`, `temperature`, `failure`) with strict physical range, dtype, and NaN/inf validation.
- **Causal Graph Engine & Observational Screening (`backend/causal/graph.py`, `validation.py`):** Explicit provenance tracking separating the documented ground-truth DAG (`provenance="reference"`) from observationally estimated structures (`provenance="estimated"`).
- **PC-Stable Observational Causal Discovery (`backend/causal/discovery.py`, `independence.py`):** Order-independent PC-Stable + Meek rules (R1–R3) with Spearman/Pearson Fisher-Z tests, explicit undirected/uncertain/conflicted edge reporting, and strictly post-hoc ground-truth evaluation.
- **`do`-Operator Intervention Engine (`backend/causal/intervention.py`, `effects.py`):** Pearl graph surgery on `IndustrialSCM` with common random numbers, exact upstream invariance (`unaffected_max_abs_diff == 0.0`), ATE, relative risk reduction %, paired percentile bootstrap 95% CIs, and observational conditioning contrast.
- **Unit-Level Pearl Counterfactuals (`backend/causal/counterfactual.py`):** Analytical continuous noise abduction + Bayesian posterior latent failure-noise sampling + boundary-censoring detection + 95% Monte Carlo uncertainty bounds.
- **Failure Diagnosis & Ranked Recommendations (`backend/causal/diagnosis.py`):** Separates observational associations from causal roles, decomposes individual machine structural risk, and ranks supported interventions with operational caveats.
- **FastAPI Backend & Dark Industrial Dashboard (`backend/api`, `dashboard/`):** 14 REST endpoints serving a 7-section interactive Plotly dashboard (Overview, Data Analysis, Causal Graph, Failure Diagnosis, Intervention Simulator, Counterfactual Analysis, Recommendations).
- **Reproducible Benchmarks & Demos (`backend/experiments`):** Automated discovery, CI coverage, counterfactual axiom, prediction calibration, and performance scaling benchmarks plus 3 live demonstration scenarios.

---

## Installation

### Prerequisites
- macOS or Linux
- Python `3.12`

### Setup

```bash
git clone https://github.com/nayanjain24/CausalTwin.git
cd CausalTwin
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Startup Instructions

Start the FastAPI backend (which also serves the interactive dashboard at `/`):

```bash
.venv/bin/uvicorn backend.api.app:app --host 127.0.0.1 --port 8000 --reload
```

Open **`http://127.0.0.1:8000/`** in your browser.

*(Optional)* Serve the static frontend separately on port `3000`:

```bash
python3 -m http.server 3000 --directory dashboard
```

---

## Running Tests

```bash
.venv/bin/pytest -v
```

Latest verified result: **64/64 tests passing** (`1.57s`) covering environment, data schema/generator, causal graph, PC-Stable discovery, `do()` interventions, Pearl counterfactuals, failure diagnosis, FastAPI endpoints, dashboard serving, robustness edge cases, and benchmarks.

---

## Demo & Benchmark Commands

```bash
# Run the 3 reproducible industrial demonstration scenarios live
.venv/bin/python -m backend.experiments.demos

# Run the complete benchmark suite (discovery, CI coverage, counterfactuals, prediction, performance)
.venv/bin/python -m backend.experiments.benchmarks
```

See [docs/LIVE_DEMO_SCRIPT.md](docs/LIVE_DEMO_SCRIPT.md) for the 5-minute walkthrough and [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) for detailed scenario outputs.

---

## Verified Benchmark Summary

Measured on Apple M4 Pro (14 cores, 48 GB RAM, Python 3.12.16) — see [docs/BENCHMARK_REPORT.md](docs/BENCHMARK_REPORT.md) for full tables:

- **Causal Discovery (`spearman_fisher_z`, `n = 10,000`, 5 seeds):** Precision `1.000`, Recall `0.688`, F1 `0.815`, Orientation Accuracy `0.625–0.875` (`12.5–15.4 ms`).
- **Intervention 95% Bootstrap CI Coverage (`30` trials × `5` levers):** Mean coverage **`92.7%`**, `|Bias| <= 0.0012`, `RMSE <= 0.0049`.
- **Counterfactual Consistency (`30` machines):** Identity max sensor error **`0.0`**, exact outcome recovery **`100%`**, upstream invariance error **`0.0`**.
- **Failure Prediction Calibration (`n = 10,000`):** ROC-AUC **`0.8574`**, Brier Score **`0.0507`**, 10-bin ECE **`0.0049`**.
- **Performance (`50,000` rows):** Generation `4.65 ms`, PC-Stable discovery `35.75 ms`, Intervention + 300 bootstrap CIs `48.79 ms`.

*Note on Screenshots:* Generated presentation figures derived directly from live benchmark runs are embedded in [submission/CausalTwin_Presentation.pptx](submission/CausalTwin_Presentation.pptx); live browser screenshots were not captured automatically because Chrome remote debugging was not enabled on the build host.

---

## Documentation & Submission Artifacts

- [Final Project Report](docs/FINAL_PROJECT_REPORT.md) — Complete 17-section technical report.
- [System Architecture](docs/ARCHITECTURE.md) — Component architecture, Mermaid diagram, data flow, and API spec.
- [Benchmark Report](docs/BENCHMARK_REPORT.md) — Actual measured discovery, CI coverage, counterfactual, prediction, and performance results.
- [Live Demo Script](docs/LIVE_DEMO_SCRIPT.md) — 5-minute presentation script with fallback commands.
- [Demo Guide](docs/DEMO_GUIDE.md) — Three reproducible industrial failure scenarios.
- [Known Limitations](docs/KNOWN_LIMITATIONS.md) — Scientific, statistical, and engineering boundaries.
- [Integration Audit Report](docs/INTEGRATION_AUDIT_REPORT.md) — Full integration audit and verification record.
- [Causal Ground Truth](docs/CAUSAL_GROUND_TRUTH.md) — Documented synthetic industrial DAG and structural equations.
- [Presentation Deck](submission/CausalTwin_Presentation.pptx) — 10-slide SpectoV SNH'26 hackathon presentation.

---

## Known Limitations

- **Synthetic Validation Only:** Interventions, counterfactuals, and machine risk scores operate on the documented synthetic `reference_scm`, not on live industrial plant telemetry.
- **Discovery Recall on Binary Thresholds:** Rank Fisher-Z tests miss threshold-only edges into rare binary `failure` (`68.8%` recall at `n = 10,000`) and assume causal sufficiency (no hidden confounders) and static cross-sectional snapshots.
- **Session Persistence & CDN:** FastAPI stores active datasets in process memory (`SessionState`), and `dashboard/index.html` loads Plotly.js from CDN.

See [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for complete details.

---

## Citation & Attribution

Developed for **SpectoV SNH'26 (Challenge SNH-AI-01)**.

Key methodological references:
- Pearl, J. (2009). *Causality: Models, Reasoning, and Inference* (2nd ed.). Cambridge University Press.
- Colombo, D., & Maathuis, M. H. (2014). *Order-Independent Constraint-Based Causal Structure Learning*. Journal of Machine Learning Research, 15, 3921–3962.
- Meek, C. (1995). *Causal Inference and Causal Explanation with Background Knowledge*. UAI 1995.
