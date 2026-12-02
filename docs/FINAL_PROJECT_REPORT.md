# CausalTwin — Final Technical Project Report

**Competition:** SpectoV SNH'26  
**Problem Statement:** SNH-AI-01 — *AI That Discovers Why a System Is Failing*  
**Repository:** `https://github.com/nayanjain24/CausalTwin`  
**Date:** 2026-12-02

---

## 1. Executive Summary

**CausalTwin** is an end-to-end industrial causal failure analysis system built to move beyond correlation-based anomaly detection toward transparent root-cause attribution, observational causal structure discovery, `do`-operator intervention simulation, and unit-level counterfactual reasoning.

The implemented system comprises:
- A reproducible, schema-validated synthetic industrial telemetry pipeline (`backend/data`),
- A Directed Acyclic Graph (DAG) engine and observational association screener (`backend/causal/graph.py`, `backend/causal/validation.py`),
- An order-independent PC-Stable observational causal discovery engine (`backend/causal/independence.py`, `backend/causal/discovery.py`),
- A reference Structural Causal Model (`IndustrialSCM`) implementing Pearl's `do(X = x)` graph surgery (`backend/causal/intervention.py`),
- Treatment-effect (ATE, relative risk reduction %) and paired percentile bootstrap confidence interval estimation (`backend/causal/effects.py`),
- A Pearl 3-step unit-level counterfactual engine (`Abduction -> Action -> Prediction`, `backend/causal/counterfactual.py`),
- A failure diagnosis and ranked intervention recommendation engine (`backend/causal/diagnosis.py`),
- A FastAPI REST service (`backend/api`) and an interactive dark industrial Plotly dashboard (`dashboard/`),
- A reproducible benchmark and demonstration harness (`backend/experiments`) verified by **64/64 passing automated tests**.

**Important Scope Distinction:** All benchmarks, interventions, and counterfactuals in this submission are validated on a **documented synthetic industrial Structural Causal Model** (`model_source="reference_scm"`), not on live plant telemetry or production customer deployments.

---

## 2. Problem Statement

Industrial rotating machinery (hydraulic pumps, compressors, turbines) generates coupled multivariate telemetry—such as temperature, vibration, lubrication film health, operating pressure, maintenance quality, and service age. When equipment fails, operators need to answer three distinct engineering questions:
1. **Structure (Why):** Which variables physically cause failure directly versus indirectly through cascading mediators?
2. **Intervention (What-If at Fleet Scale):** If we intervene to change a controllable lever—`do(lubrication_level = 0.90)` or `do(operating_pressure = 4.5)`—how much will failure probability drop, and what is the uncertainty?
3. **Counterfactual (Retrospective Attribution):** Given a specific machine that *already failed*, would it still have failed had a corrective action been taken beforehand, holding its unobserved wear and noise fixed?

---

## 3. Existing Limitations of Conventional Failure Prediction

Conventional predictive maintenance models estimate conditional associations $P(F = 1 \mid X = x)$ from historical logs. While useful for alerting, purely associational models suffer from four structural flaws:
- **Symptom vs. Root-Cause Conflation:** High temperature strongly correlates with failure, yet cooling a hot bearing externally does not fix upstream lubrication starvation or bearing wear.
- **Confounding Bias:** In our verified 10,000-machine benchmark (`seed = 42`), observational filtering $P(F = 1 \mid T \in [63, 67]^\circ\text{C}) = 0.91\%$ underestimates post-intervention risk by ~35% compared to true interventional $P(F = 1 \mid \text{do}(T = 65^\circ\text{C})) = 1.39\%$, because machines that *naturally* run cool also tend to be younger, better lubricated, and under lower pressure.
- **Inability to Evaluate Actions (`do`-Calculus):** Conditioning on an observation is not equivalent to intervening on a system; modifying a variable breaks its incoming causal links.
- **Opaque Uncertainty:** Point-estimate anomaly scores rarely distinguish statistical association from causal evidence or quantify finite-sample uncertainty.

---

## 4. Proposed CausalTwin Solution

CausalTwin enforces strict scientific separation across three layers of Pearl's Causal Hierarchy:
1. **Association & Discovery (Rung 1):** Screen observational associations and estimate a Completed Partially Directed Acyclic Graph (CPDAG) strictly from data using PC-Stable (`provenance="estimated"`), explicitly marking unidentifiable edge directions and orientation conflicts as uncertain.
2. **Intervention (Rung 2):** Apply Pearl's `do(X = x)` graph surgery on the documented `IndustrialSCM` (`model_source="reference_scm"`) to compute Average Treatment Effect (ATE), relative risk reduction %, downstream physical shifts, and paired percentile bootstrap 95% confidence intervals.
3. **Counterfactuals (Rung 3):** Perform unit-level `Abduction -> Action -> Prediction` on observed machine records to invert continuous exogenous noise, sample Bayesian posterior latent failure noise, and estimate counterfactual failure probabilities with 95% Monte Carlo uncertainty bounds.

---

## 5. System Architecture

CausalTwin is organized as a modular Python 3.12 backend with a FastAPI REST API and a dark industrial Plotly web dashboard (detailed with Mermaid diagrams in `docs/ARCHITECTURE.md`):
- `backend/data/`: Schema definitions (`schema.py`) and SCM-backed synthetic generator (`generator.py`).
- `backend/causal/`: DAG engine (`graph.py`), validation & screening (`validation.py`), Fisher-Z independence tests (`independence.py`), PC-Stable discovery (`discovery.py`), `IndustrialSCM` & `do()` engine (`intervention.py`), ATE & bootstrap CIs (`effects.py`), Pearl counterfactuals (`counterfactual.py`), and diagnosis/recommendations (`diagnosis.py`).
- `backend/api/`: FastAPI application (`app.py`) and Pydantic request/response schemas (`schemas.py`), serving both `/api/*` endpoints and static `dashboard/` assets.
- `dashboard/`: Zero-build interactive web interface (`index.html`, `styles.css`, `app.js`) with Plotly.js charts across 7 operational views (Overview, Data Analysis, Causal Graph, Failure Diagnosis, Intervention Simulator, Counterfactual Analysis, Recommendations).
- `backend/experiments/`: Reproducible benchmark suite (`benchmarks.py`) and 3 live demonstration scenarios (`demos.py`).

---

## 6. Data Generation and Processing

The data layer (`backend/data/schema.py`, `backend/data/generator.py`) defines a 7-variable industrial telemetry schema:
- **Exogenous roots:** `machine_age` ($[0, 20]$ yr), `maintenance_quality` ($[0, 1]$ score), `operating_pressure` ($[1, 12]$ bar)
- **Intermediate physical states:** `lubrication_level` ($[0.05, 1.0]$ ratio), `vibration` ($[0.1, 25.0]$ mm/s RMS), `temperature` ($[20, 150]$ °C)
- **Outcome:** `failure` ($\{0, 1\}$ binary integer)

`generate_industrial_dataset()` delegates directly to `sample_exogenous_state()` and `IndustrialSCM.simulate()` so observational data generation and interventional simulation share a single authoritative implementation. `validate_dataset()` enforces non-emptiness, exact columns, numeric (non-boolean) dtypes, zero NaN/inf values, physical range bounds, and binary integer `failure` values.

---

## 7. Causal Discovery Methodology

`backend/causal/discovery.py` implements **PC-Stable** (Colombo & Maathuis, 2014) with **Meek's orientation rules (R1–R3)** using precomputed correlation matrices and Fisher-Z partial correlation tests (`spearman_fisher_z` default, `pearson_fisher_z` linear-Gaussian comparator) in `backend/causal/independence.py`:
1. **Order-Independent Skeleton Discovery:** Adjacency sets are frozen at the start of each conditioning level $|S| = \ell$, eliminating column-order sensitivity. Near-singular conditioning submatrices (`cond > 1e12`) automatically fall back to `pinv` with positive-diagonal guards.
2. **V-Structure Orientation:** Unshielded triples `X - Z - Y` with `Z not in sepset(X, Y)` propose `X -> Z <- Y`. Conflicting bidirectional or cycle-inducing proposals are never silently forced; they remain undirected and are recorded in `conflicted_edges` / `uncertain_edges`.
3. **Meek Propagation (R1–R3):** Propagates logically forced orientations until convergence while preserving acyclicity.
4. **Strict Ground-Truth Separation:** Discovery never accesses the reference DAG; `evaluate_discovery_against_ground_truth()` runs strictly post-hoc.

---

## 8. Structural Causal Model

The reference SCM (`docs/CAUSAL_GROUND_TRUTH.md`, `backend/causal/intervention.py`) models 16 documented directed edges across 7 variables in topological order $(A, M, P) \to L \to V \to T \to F$, incorporating physically grounded nonlinearities:
- Power-law seal wear $(A/20)^{1.5}$ in `lubrication_level` and quadratic bearing wear $(A/20)^2$ in `vibration`,
- Exponential boundary-friction vibration escalation $4.80 e^{-3.80 L}$,
- Quadratic dry-friction heating $28.0(1 - L)^2$ and load-lubrication interaction $(1 - L)P$,
- Piecewise-quadratic thermal ($T > 95^\circ\text{C}$) and vibration ($V > 5.5\text{ mm/s}$) overload hazards, plus hinge penalties for overpressure ($P > 8.5\text{ bar}$) and lubricant starvation ($L < 0.35$),
- Complete mediation of `maintenance_quality` through `lubrication_level` and `vibration` (no direct edge to `temperature` or `failure`).

---

## 9. Intervention Analysis Using `do`-Operator Semantics

`IndustrialSCM.simulate(exogenous_state, interventions)` implements Pearl's graph surgery for the 5 controllable levers (`temperature`, `vibration`, `lubrication_level`, `operating_pressure`, `maintenance_quality`):
- Constructs `mutilated_graph` with all incoming edges to intervened variables removed.
- Replaces intervened structural equations with constant setpoints.
- Recomputes only downstream descendants in topological order using **common random numbers** (`ExogenousState`), guaranteeing exact upstream invariance (`unaffected_max_abs_diff == 0.0`).
- `estimate_intervention_effect()` computes baseline $P(F=1)$, interventional $P(F=1 \mid \text{do}(X=x))$, $\text{ATE} = P(F=1 \mid \text{do}(X=x)) - P(F=1)$, and relative risk reduction percentage, alongside `compute_observational_conditional_failure_rate()` to expose confounding bias.

---

## 10. Counterfactual Reasoning

`backend/causal/counterfactual.py` implements Pearl's 3-step counterfactual procedure for any individual observed machine record:
1. **Abduction:** Analytically inverts continuous structural equations to recover $(\hat{\varepsilon}_L, \hat{\varepsilon}_V, \hat{\varepsilon}_T)$ and flags any sensors sitting on physical clipping boundaries (`boundary_censored_variables`). Samples posterior draws of latent failure noise $(\varepsilon_F, U_F) \mid (F_{\text{obs}}, \eta_{\text{obs}})$ using exact Bayesian importance weights and exact conditional truncated uniform draws.
2. **Action:** Applies `do(X = x)` graph surgery.
3. **Prediction:** Propagates forward in topological order using the abducted noise terms to compute exact counterfactual sensor states and counterfactual failure probability $P(F_{\text{do}(X=x)} = 1 \mid \text{evidence})$ with a 95% Monte Carlo uncertainty interval.

---

## 11. Uncertainty Estimation

CausalTwin quantifies uncertainty transparently without fabricating intervals:
- **Interventions:** Paired percentile nonparametric bootstrap (`_paired_bootstrap_cis`, default `n_bootstrap = 500`, `ci_level = 0.95`) resampling paired `(F_base, F_do)` outcomes to produce 95% CIs for baseline probability, interventional probability, ATE, and relative risk reduction %.
- **Counterfactuals:** 400-replicate bootstrap over posterior Monte Carlo draws (`n_mc_samples = 2,000`) plus explicit boundary-censoring flags.
- **Causal Discovery:** Explicit reporting of undirected Markov-equivalence edges, orientation conflicts, and borderline p-value edges (`uncertain_edges`).

---

## 12. Failure Diagnosis and Recommendations

`backend/causal/diagnosis.py` strictly separates observational and causal evidence:
- **Dataset-Level Diagnosis (`diagnose_failure_drivers`):** Reports marginal Spearman $r$ and full-set partial $r$ with `failure` alongside documented reference-DAG causal roles (direct parent vs. indirect upstream ancestor), explicitly noting that correlations do not prove causation.
- **Machine-Level Diagnosis (`diagnose_machine`):** Decomposes deterministic structural failure-logit contributions by parent variable and flags active physical hazard thresholds (`T > 95 °C`, `V > 5.5 mm/s`, `P > 8.5 bar`, `L < 0.35`).
- **Ranked Recommendations (`recommend_interventions`):** Evaluates 6 supported interventions via `compare_interventions()`, ranks them by relative risk reduction % with 95% CIs, and attaches explicit engineering rationales and operational limitations.

---

## 13. Experimental Methodology

All experiments are codified in `backend/experiments/benchmarks.py` and `backend/experiments/demos.py` and executed on Apple M4 Pro (14 cores, 48 GB RAM, macOS 27.2.1, Python 3.12.16). Evaluation strictly separates:
1. **Causal Discovery Evaluation:** Post-hoc comparison of estimated CPDAGs against the 16-edge reference DAG across `n in {1000, 10000, 50000}` and 5 random seeds.
2. **Intervention & CI Coverage Evaluation:** Comparison against a high-precision `n = 200,000` reference ATE across `30` independent seeds (`n = 2,000`, `n_bootstrap = 200`).
3. **Counterfactual Consistency Evaluation:** Verification of Pearl's identity axiom, upstream invariance, and monotonicity across 30 observed machines.
4. **Failure Prediction Evaluation:** Held-out (`n = 10,000`, `seed = 2026`) ROC-AUC, PR-AUC, Brier score, log-loss, and 10-bin ECE.

---

## 14. Actual Benchmark Results

All results below are actual measured outputs documented in `docs/BENCHMARK_REPORT.md`:

- **Causal Graph Recovery (`spearman_fisher_z`, `alpha = 0.01`):**
  - `n = 1,000`: Precision `1.000`, Recall `0.375`, F1 `0.545`, Orientation Accuracy `0.667` (`5.60 ms`)
  - `n = 10,000` (5 seeds): Precision `1.000`, Recall `0.688`, F1 `0.815` (identical across all 5 seeds); Orientation Accuracy `0.625–0.875` (`12.5–15.4 ms`)
  - `n = 50,000`: Precision `0.929` (`pearson_fisher_z`: `1.000`), Recall `0.813`, F1 `0.867` (`pearson_fisher_z`: `0.897`), Orientation Accuracy `0.846` (`pearson_fisher_z`: `0.917`)
- **Intervention ATE & 95% CI Coverage (`30` trials × `5` levers):**
  - `|Bias| <= 0.0012`, `RMSE <= 0.0049`, mean empirical 95% CI coverage **`92.7%`** (`139/150` trials).
- **Counterfactual Axiom Consistency (`30` machines):**
  - Identity max sensor error: **`0.0`**; exact factual outcome recovery: **`100%` (`30/30`)**; upstream invariance max error: **`0.0`**.
- **Failure Prediction & Calibration (`n = 10,000`, prevalence `6.76%`):**
  - ROC-AUC **`0.8574`**, PR-AUC **`0.3913`**, Brier Score **`0.0507`**, Log-Loss **`0.1834`**, 10-bin ECE **`0.0049`**.
- **Runtime Scaling (`1,000` / `10,000` / `50,000` rows):**
  - Generation + validation: `0.53 ms` / `1.26 ms` / `4.65 ms`
  - PC-Stable discovery: `5.35 ms` / `13.62 ms` / `35.75 ms`
  - Intervention + 300 bootstrap CIs: `3.12 ms` / `11.40 ms` / `48.79 ms`
  - Unit-level counterfactual (`n_mc = 2,000`): mean **`3.28 ms`**, p95 **`3.44 ms`**
- **Automated Test Suite:** **64/64 tests passing** (`1.57s`), plus verified clean-startup live HTTP end-to-end execution.

---

## 15. Technical Limitations

Full details are documented in `docs/KNOWN_LIMITATIONS.md`:
1. **Synthetic Validation Only:** Interventional and counterfactual computations rely on the documented synthetic `reference_scm`; no live industrial plant validation has been performed.
2. **Observational Discovery Limits:** Rank Fisher-Z tests miss threshold-only edges into rare binary `failure` (`68.8%` recall at `n = 10,000`) and can produce occasional v-structure reversals without temporal/tier constraints.
3. **Causal Sufficiency & Static Snapshots:** Assumes no hidden confounders and no time-lagged feedback loops.
4. **Boundary Censoring:** Sensors observed at physical clipping boundaries have only partially identifiable noise during counterfactual abduction (flagged explicitly).
5. **Engineering Scope:** FastAPI uses single-process in-memory session state; Plotly.js is loaded via CDN in `dashboard/index.html`; automated Chrome DevTools visual driving was unavailable on the test host because Chrome remote debugging was not enabled (all HTTP/ASGI endpoints and dashboard assets were verified directly).

---

## 16. Future Improvements

1. **Temporal / Dynamic Causal Discovery:** Extend to time-series telemetry (e.g., PCMCI / Granger-constrained DAGs) to model lagged degradation feedback loops (`temperature(t) -> lubrication_level(t+1)`).
2. **Nonlinear / Kernel Independence Tests:** Add KCI / HSIC conditional independence tests and domain tier constraints (forbidding outcome-to-sensor reversals) to improve discovery recall on thresholded failures.
3. **Learned / Semi-Parametric SCMs:** Support fitting structural equations from real plant telemetry with explicit structural-model uncertainty propagation.
4. **Cost-Aware & Soft Interventions:** Incorporate maintenance cost, downtime, and stochastic actuator compliance into intervention recommendations.
5. **Production Persistence & Offline Assets:** Replace in-memory `SessionState` with persistent storage and vendor Plotly.js locally for air-gapped industrial environments.

---

## 17. Conclusion

CausalTwin demonstrates a scientifically disciplined, fully integrated industrial causal failure analysis platform. By keeping observational discovery strictly separated from reference ground truth, enforcing Pearl's `do`-operator and 3-step counterfactual semantics, quantifying uncertainty via bootstrap and posterior Monte Carlo intervals, and exposing every capability through a fast FastAPI backend and dark industrial Plotly dashboard, CausalTwin provides a verifiable foundation for answering *why* industrial systems fail and *what interventions actually reduce risk*.
