# CausalTwin

**Industrial Causal Failure Analysis System**  
*SpectoV SNH'26 — Challenge SNH-AI-01*

## Overview

CausalTwin is an industrial causal failure analysis system designed to move beyond correlation-based anomaly detection toward root-cause identification, failure propagation modeling, and counterfactual intervention analysis for complex industrial assets and processes.

By combining structured industrial telemetry pipelines, causal graph modeling, experimental validation harnesses, an API service layer, and an interactive dashboard, CausalTwin aims to provide engineers with explainable, actionable insights into why equipment failures occur and which interventions can prevent cascading faults.

## Project Structure

```text
CausalTwin/
├── backend/
│   ├── data/           # Industrial telemetry schema, validation, and synthetic SCM data generator
│   ├── causal/         # Reference DAG, validation, PC-Stable discovery, SCM do()-interventions, counterfactuals, diagnosis, ATE & bootstrap CIs
│   ├── experiments/    # Simulation, benchmarking, and evaluation harnesses (planned)
│   └── api/            # FastAPI REST service layer & dashboard static host
├── dashboard/          # Interactive dark industrial analytics dashboard (HTML/CSS/JS + Plotly)
├── tests/              # Automated unit, integration, API, and end-to-end test suite
├── docs/               # Architecture, ground truth, discovery, intervention, and audit documentation
├── .gitignore
├── README.md
├── requirements.txt
└── pyproject.toml
```

## Development Environment Setup

### Prerequisites
- macOS (or Linux)
- Python 3.12

### Virtual Environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Running Tests

```bash
.venv/bin/pytest
```

### Running the Backend & Interactive Dashboard

Start the FastAPI backend (which also serves the interactive dashboard at `http://127.0.0.1:8000/`):

```bash
.venv/bin/uvicorn backend.api.app:app --host 127.0.0.1 --port 8000 --reload
```

Optional: if you prefer serving `dashboard/` separately on port `3000`:

```bash
python3 -m http.server 3000 --directory dashboard
```

## Documentation

- [Project Scope](docs/PROJECT_SCOPE.md) — System definition, objectives, architecture boundaries, and milestone roadmap.
- [Milestone 0 Report](docs/MILESTONE_0_REPORT.md) — Environment verification, dependency installation, and initialization results.
- [Causal Ground Truth](docs/CAUSAL_GROUND_TRUTH.md) — Documented synthetic industrial DAG and structural equations.
- [Causal Graph Engine](docs/CAUSAL_GRAPH_ENGINE.md) — DAG representation, queries, validation, and observational association screening.
- [Causal Discovery](docs/CAUSAL_DISCOVERY.md) — PC-Stable observational discovery, Meek orientation rules, and post-hoc evaluation.
- [Intervention Engine](docs/INTERVENTION_ENGINE.md) — Reference SCM `do(X = x)` interventions, ATE, risk reduction, and paired bootstrap CIs.
- [Integration Audit Report](docs/INTEGRATION_AUDIT_REPORT.md) — Full project integration audit, verification results, and remaining limitations.
- [Benchmark Report](docs/BENCHMARK_REPORT.md) — Reproducible causal discovery, CI coverage, counterfactual consistency, prediction, and performance benchmarks.
- [Demo Guide](docs/DEMO_GUIDE.md) — Startup commands, walkthrough checklist, and three reproducible industrial demonstration scenarios.
- [Known Limitations](docs/KNOWN_LIMITATIONS.md) — Documented scientific, statistical, and engineering limitations.

## Current Status

All core milestones (data pipeline, reference DAG, PC-Stable causal discovery, reference-SCM `do(X = x)` interventions, ATE & paired bootstrap CIs, Pearl 3-step counterfactuals, failure diagnosis & recommendations, FastAPI backend, interactive Plotly dashboard, and reproducible benchmarks/demos in `backend/experiments`) are implemented and verified.
