# CausalTwin — Project Scope

**Project:** CausalTwin  
**Challenge:** SpectoV SNH'26 — SNH-AI-01  
**Domain:** Industrial Causal Failure Analysis System

---

## 1. Problem Statement

Modern industrial systems—such as manufacturing lines, rotating machinery, power distribution networks, and process plants—generate high-dimensional multivariate telemetry (temperature, vibration, pressure, flow, current, control setpoints). Traditional predictive maintenance and anomaly detection systems rely heavily on statistical correlations, which frequently flag downstream symptoms rather than upstream root causes and cannot reliably answer *"what-if"* operational questions.

**CausalTwin** addresses this gap by modeling industrial subsystems as causal structures capable of:
1. Distinguishing true root-cause fault triggers from cascading downstream effects.
2. Representing causal dependencies across physical sensors, actuators, and operating regimes.
3. Supporting counterfactual and interventional reasoning to evaluate corrective actions before applying them to live equipment.

## 2. System Objectives

- **Data Ingestion & Representation (`backend/data`):** Standardize industrial time-series telemetry, fault event logs, and asset metadata for downstream causal modeling.
- **Causal Failure Modeling (`backend/causal`):** Represent directed causal relationships, perform root-cause attribution, and estimate interventional/counterfactual effects on failure outcomes.
- **Experimental Validation (`backend/experiments`):** Provide reproducible synthetic and benchmark failure scenarios to evaluate causal discovery accuracy, root-cause ranking, and intervention fidelity.
- **Service API (`backend/api`):** Expose structured, type-validated REST endpoints (FastAPI + Pydantic) for running analyses, querying causal graphs, and serving telemetry summaries.
- **Operator Dashboard (`dashboard`):** Present causal failure graphs, root-cause diagnostics, and counterfactual scenario comparisons in an interpretable interface.

## 3. Technical Stack

| Layer | Technology |
| :--- | :--- |
| Runtime | Python 3.12 |
| Numerical & Data Processing | `numpy`, `pandas`, `scipy` |
| Graph Modeling & Visualization | `networkx`, `matplotlib` |
| API & Validation | `fastapi`, `uvicorn`, `pydantic` |
| Testing | `pytest` |

## 4. Scope Boundaries

### In Scope (Planned Across Milestones)
- Modular Python backend architecture tailored for industrial causal failure analysis.
- Reproducible data and experiment workflows using open or synthetic industrial telemetry datasets.
- Explainable causal graph outputs and root-cause attribution reports.
- REST API and visual dashboard integration.
- Automated test coverage for each module.

### Out of Scope for Milestone 0
- Implementation of causal discovery, structural causal model (SCM), or inference algorithms.
- External API credentials, cloud deployments, or production infrastructure.
- Git repository initialization or remote publishing.

## 5. Milestone Progression

- **Milestone 0 (Current):** Complete development environment initialization, directory scaffolding, Python 3.12 virtual environment, dependency verification, baseline tests, and foundational documentation.
- **Subsequent Milestones:** Telemetry schema & synthetic/benchmark industrial failure data generation, causal graph & root-cause analysis engine, API integration, and operator dashboard.
