# CausalTwin — Known Scientific & Engineering Limitations

CausalTwin is designed to be transparent about the boundaries of observational causal discovery, structural modeling, and synthetic validation.

---

## 1. Scientific & Statistical Limitations

1. **Interventions & Counterfactuals Depend on the Reference SCM:**
   - `IndustrialSCM`, `estimate_intervention_effect()`, `run_counterfactual()`, and `diagnose_machine()` evaluate the documented synthetic structural equations (`model_source="reference_scm"`).
   - Observational causal discovery (`backend/causal/discovery.py`) alone does **not** identify functional forms or interventional magnitudes. Applying CausalTwin to a real industrial plant would require learning or calibrating domain-specific structural equations (e.g., via randomized maintenance trials, physics-informed models, or instrumental variables).
2. **Observational Discovery Limits on Nonlinear & Binary Mechanisms:**
   - PC-Stable with Fisher-Z (`spearman_fisher_z` / `pearson_fisher_z`) achieves `~1.00` skeleton precision at `n = 10,000`, but misses threshold-only edges into the rare binary `failure` outcome (`68.8%` recall at `n = 10,000`; `81.3%` at `n = 50,000`).
   - Missing edges around `failure` can induce occasional v-structure orientation reversals (`orientation_accuracy ~ 0.625–0.875` at `n = 10,000`). Real deployments should incorporate temporal ordering / domain tier constraints or nonparametric kernel conditional independence tests (e.g., KCI/HSIC).
3. **Causal Sufficiency (No Hidden Confounders):**
   - Both PC-Stable and `IndustrialSCM` assume all common causes of the 7 observed variables are measured. Unobserved confounders (e.g., ambient humidity, operator shift, raw material batch) can bias observational discovery and unadjusted effect estimates.
4. **Static Cross-Sectional Snapshot Semantics:**
   - Observations are modeled as independent steady-state snapshots. Time-lagged feedback loops (e.g., prolonged high temperature accelerating future seal wear and lubricant loss at `t + 1`) are not modeled.
5. **Boundary Censoring in Unit-Level Counterfactual Abduction:**
   - When an observed continuous sensor sits at its physical clipping boundary (e.g., `temperature = 150.0 °C` or `lubrication_level = 0.05`), exact additive noise inversion is only partially identifiable. CausalTwin detects and reports `boundary_censored_variables` explicitly rather than hiding this uncertainty.
6. **Idealized Hard Interventions (`do(X = x)`):**
   - Interventions set variables to exact constant setpoints without modeling actuator lag, partial compliance, maintenance downtime, or economic cost.
7. **Simulation vs. Structural Uncertainty:**
   - Paired bootstrap CIs (interventions) and Monte Carlo posterior CIs (counterfactuals) quantify finite-sample and stochastic outcome uncertainty; they do **not** quantify structural model misspecification.

---

## 2. Engineering & Deployment Limitations

1. **In-Memory Session State:**
   - The FastAPI backend (`backend/api/app.py`) stores the active dataset in process memory (`SessionState`). Restarting the server clears the loaded dataset, and concurrent multi-user isolation is not implemented.
2. **CDN Dependency for Plotly.js in the Dashboard:**
   - `dashboard/index.html` loads Plotly.js (`plotly-2.35.2.min.js`) from `cdn.plot.ly`. In completely air-gapped offline environments, Plotly.js would need to be vendored locally into `dashboard/`.
3. **No-Failure Datasets Cannot Run PC-Stable Discovery:**
   - If a dataset has zero failures (`failure` is constant `0`), conditional independence testing raises `IndependenceTestError` (HTTP `400` in the API) because correlation with a zero-variance variable is undefined. Failure diagnosis and SCM interventions remain functional.
4. **Automated Chrome Visual Verification:**
   - During Milestone 7 validation, automated Chrome DevTools browser control could not attach because Chrome remote debugging (`DevToolsActivePort`) was not enabled on the host machine; all API endpoints, static dashboard assets, and error states were verified via in-process ASGI tests and live HTTP requests against `uvicorn`.
