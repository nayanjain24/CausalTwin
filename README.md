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
│   ├── causal/         # Reference DAG, validation, PC-Stable discovery, SCM do()-interventions, ATE & bootstrap CIs
│   ├── experiments/    # Simulation, benchmarking, and evaluation harnesses (planned)
│   └── api/            # FastAPI service layer (planned)
├── dashboard/          # Interactive visualization and operator interface (planned)
├── tests/              # Automated unit, integration, and end-to-end test suite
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

## Documentation

- [Project Scope](docs/PROJECT_SCOPE.md) — System definition, objectives, architecture boundaries, and milestone roadmap.
- [Milestone 0 Report](docs/MILESTONE_0_REPORT.md) — Environment verification, dependency installation, and initialization results.
- [Causal Ground Truth](docs/CAUSAL_GROUND_TRUTH.md) — Documented synthetic industrial DAG and structural equations.
- [Causal Graph Engine](docs/CAUSAL_GRAPH_ENGINE.md) — DAG representation, queries, validation, and observational association screening.
- [Causal Discovery](docs/CAUSAL_DISCOVERY.md) — PC-Stable observational discovery, Meek orientation rules, and post-hoc evaluation.
- [Intervention Engine](docs/INTERVENTION_ENGINE.md) — Reference SCM `do(X = x)` interventions, ATE, risk reduction, and paired bootstrap CIs.
- [Integration Audit Report](docs/INTEGRATION_AUDIT_REPORT.md) — Full project integration audit, verification results, and remaining limitations.

## Current Status

- **Implemented & Verified:** Synthetic industrial SCM data generator & schema validation (`backend/data`), reference DAG & validation (`backend/causal/graph.py`, `backend/causal/validation.py`), observational PC-Stable causal discovery (`backend/causal/independence.py`, `backend/causal/discovery.py`), and `do(X = x)` intervention & ATE/bootstrap CI engine (`backend/causal/intervention.py`, `backend/causal/effects.py`).
- **Not Yet Implemented (Planned):** Unit-level counterfactual abduction (`Abduction -> Action -> Prediction` for observed machine records), failure diagnosis & recommendation engine, FastAPI REST endpoints (`backend/api`), experimental benchmark harnesses (`backend/experiments`), and operator dashboard (`dashboard`).
