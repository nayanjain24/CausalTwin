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
│   ├── causal/         # Causal discovery, structural modeling, and counterfactual analysis (planned)
│   ├── data/           # Industrial telemetry ingestion and preprocessing (planned)
│   ├── experiments/    # Simulation, benchmarking, and evaluation harnesses (planned)
│   └── api/            # FastAPI service layer (planned)
├── dashboard/          # Interactive visualization and operator interface (planned)
├── tests/              # Automated unit and integration test suite
├── docs/               # Architecture, scope, and milestone documentation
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

## Current Status

**Milestone 0 (Project Initialization):** Complete — directory structure, Python 3.12 virtual environment, verified dependency stack, baseline tests, and initial documentation are configured. Causal modeling and data pipelines will begin in subsequent milestones.
