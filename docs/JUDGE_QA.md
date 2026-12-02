# CausalTwin — Technical Judge Q&A (30 Questions)

All answers below reflect the actual verified implementation in `backend/`, `dashboard/`, and measured results in `docs/BENCHMARK_REPORT.md` (64/64 tests passing, release candidate `v1.0.0-rc1`).

---

## Section A: Why Causal Inference vs. Ordinary Prediction

### 1. Why use causal inference instead of an ordinary predictive maintenance model (e.g., XGBoost or LSTM)?
Ordinary predictive models estimate observational conditional probabilities $P(F = 1 \mid X = x)$. They excel at alerting when failure is imminent, but they cannot distinguish downstream symptoms from upstream causes or predict the effect of an engineering intervention. In CausalTwin (`n = 10,000, seed = 42`), observational filtering $P(F = 1 \mid T \in [63, 67]^\circ\text{C}) = 0.91\%$ underestimates post-intervention risk by ~35% compared to true interventional $P(F = 1 \mid \text{do}(T = 65^\circ\text{C})) = 1.39\%$, because naturally cool machines are also younger, better lubricated, and under lower pressure.

### 2. If your structural model already achieves `ROC-AUC = 0.8574`, why isn't prediction enough?
Prediction answers *"Will this machine fail if we do nothing?"* (`Rung 1`). Operators need to answer *"Which lever should we change?"* (`Rung 2: do(X = x)`) and *"Would this failed machine have survived if we had replenished lubrication?"* (`Rung 3: Counterfactuals`). A high-AUC classifier can still rank a downstream symptom (`temperature`) above an upstream root lever (`maintenance_quality`, which has zero direct edge to `failure` in our DAG yet reduces fleet failure risk by `54.1%` under `do(M = 0.95)`).

### 3. How do you prevent the dashboard from presenting correlation as causation?
Three explicit mechanisms enforce separation:
1. **Provenance tags:** Every graph and assessment carries `provenance="reference"` vs. `provenance="estimated"`.
2. **Observational screening (`backend/causal/validation.py`):** Outputs undirected edges (`adjacent_direction_uncertain`) and flags marginally independent pairs that become correlated under full conditioning as potential **collider bias (`uncertain`)**, with an explicit disclaimer.
3. **Failure Diagnosis (`backend/causal/diagnosis.py`) & Intervention Contrast:** Side-by-side display of observational Spearman/partial correlations vs. reference-SCM causal roles, plus explicit contrast between $P(F=1 \mid X \approx x)$ and $P(F=1 \mid \text{do}(X=x))$.

### 4. What is an example of collider bias in your system?
Exogenous roots `machine_age` and `operating_pressure` are independent by construction ($A \perp P$), yet both feed into `lubrication_level`, `vibration`, `temperature`, and `failure`. Conditioning on all other variables opens collider paths and induces spurious partial correlation. `assess_observational_structure()` detects when a pair is marginally independent but conditionally associated and flags it as `"uncertain"` rather than reporting a direct edge.

---

## Section B: Causal Discovery Methodology

### 5. How is observational causal discovery implemented?
`backend/causal/discovery.py` implements **PC-Stable** (Colombo & Maathuis, 2014) with **Meek's orientation rules (R1–R3)**. It starts from a complete undirected graph, freezes adjacency snapshots at each conditioning level $|S| = \ell$ for column-order independence, prunes edges where $X \perp Y \mid S$ at significance level $\alpha$, orients unshielded v-structures ($X \to Z \leftarrow Y$ when $Z \notin \text{sepset}(X, Y)$), and applies Meek R1–R3 until convergence.

### 6. Does causal discovery ever peek at the reference ground-truth graph?
No. `discover_causal_structure(df)` accepts only the observational DataFrame and hyperparameters (`alpha`, `test_name`, `max_cond_set_size`). Ground-truth comparison happens strictly post-hoc in `evaluate_discovery_against_ground_truth(result, reference_graph)`.

### 7. What conditional independence tests do you use, and why?
`backend/causal/independence.py` provides two Fisher-Z partial correlation tests computed via precision-matrix inversion ($r_{xy|Z} = -P_{01}/\sqrt{P_{00}P_{11}}$):
- `spearman_fisher_z` (default): rank-transforms columns first for robustness to monotonic nonlinearities.
- `pearson_fisher_z`: standard linear-Gaussian baseline for comparison.
Both guard against ill-conditioned/collinear submatrices (`np.linalg.cond(sub_corr) > 1e12` triggers `pinv` with a positive-diagonal check).

### 8. Why does PC-Stable only achieve `68.8%` recall at `n = 10,000` (and `81.3%` at `n = 50,000`)?
Because the failure mechanism is a rare binary outcome (~6.8% prevalence) driven by piecewise hinge thresholds (`max(0, P - 8.5)`, `max(0, 0.35 - L)`) and nonlinear interactions (`(1 - L) * P`). Global rank partial correlations understate threshold-only effects, causing edges like `failure -- operating_pressure` and `failure -- lubrication_level` to be pruned at `n = 10,000`. We report this honestly rather than tuning or hiding it.

### 9. Why do you sometimes see reversed edges like `failure --> vibration` in discovered CPDAGs?
When weak thresholded edges around `failure` are missed in stage 1, spurious unshielded triples appear in stage 2, causing v-structure orientation errors (`orientation_accuracy` ranges `0.625–0.875` across 5 seeds at `n = 10,000`). In a production plant, temporal ordering or domain tier constraints (forbidding an outcome from causing upstream sensors) or kernel tests (KCI/HSIC) would prevent physically impossible reversals.

### 10. How do you handle orientation conflicts and Markov equivalence?
If two v-structures (or Meek rules) propose both `A -> B` and `B -> A`, or if a proposed orientation would create a directed cycle, the edge is left **undirected** and explicitly recorded in `conflicted_edges` and `uncertain_edges`. Edges whose direction is unidentifiable in the Markov equivalence class remain undirected (`A --- B`) and render as dashed amber lines in the dashboard.

### 11. Is PC-Stable reproducible and independent of column order?
Yes. Freezing adjacency lists at each conditioning level $|S| = \ell$ guarantees order independence. `tests/test_causal_discovery.py::test_pc_reproducibility_and_column_order_independence` verifies that reversing all column orders produces the exact same `directed_edges` and `undirected_edges`.

---

## Section C: Structural Causal Model & `do`-Operator Interventions

### 12. How does the `do`-operator work in CausalTwin?
`IndustrialSCM.simulate(exogenous_state, interventions)` in `backend/causal/intervention.py` implements Pearl's graph surgery:
1. Constructs `mutilated_graph` with all incoming edges to intervened variables removed.
2. Replaces each intervened variable's structural equation with the constant setpoint `x`.
3. Recomputes only downstream descendants in topological order (`lubrication_level -> vibration -> temperature -> failure`) using the exact same `ExogenousState` draws (common random numbers).
4. Leaves all upstream and non-descendant variables bit-for-bit identical (`unaffected_max_abs_diff == 0.0`).

### 13. Are the synthetic data generator and the intervention SCM guaranteed to match?
Yes. During our integration audit, we eliminated equation duplication: `backend/data/generator.py` delegates directly to `sample_exogenous_state()` and `IndustrialSCM.simulate(exo, interventions=None)`. Bit-for-bit parity is guaranteed by construction and verified by automated tests across default and custom `failure_intercept` values.

### 14. Why can't users intervene on `machine_age` or `failure`?
`INTERVENABLE_VARIABLES` restricts interventions to physically actionable operational levers: `temperature`, `vibration`, `lubrication_level`, `operating_pressure`, and `maintenance_quality`. `machine_age` is an immutable asset property, and `failure` is the target outcome. Attempting to intervene on either raises `InterventionError` (HTTP `400` in the API).

### 15. How do you calculate Average Treatment Effect (ATE) and Relative Risk Reduction?
In `backend/causal/effects.py`, on $n$ paired observations $(F_i^{\text{base}}, F_i^{\text{do}})$ sharing the same `ExogenousState`:
- $\widehat{\text{ATE}} = \hat{P}(F = 1 \mid \text{do}(X = x)) - \hat{P}(F = 1)$ (negative means reduced failure risk).
- $\widehat{\text{RR}}\% = \frac{\hat{P}(F = 1) - \hat{P}(F = 1 \mid \text{do}(X = x))}{\hat{P}(F = 1)} \times 100\%$.

### 16. Why use common random numbers (`ExogenousState`) for baseline vs. intervention?
Using identical exogenous roots $(A, M, P)$ and structural noise draws $(\varepsilon_L, \varepsilon_V, \varepsilon_T, \varepsilon_F, U_F)$ across baseline and intervened simulations eliminates Monte Carlo pairing noise, enforces exact upstream invariance (`0.0` max diff), and yields tighter, properly paired bootstrap confidence intervals.

### 17. Can CausalTwin evaluate simultaneous multi-variable interventions?
Yes. Both `IndustrialSCM.simulate()` and `POST /api/interventions/simulate` accept any non-empty subset of the 5 intervenable variables—for example, `{"maintenance_quality": 0.95, "operating_pressure": 4.5}`, which achieves `84.3%–88.8%` relative risk reduction across `n = 10k` / `5k` runs.

---

## Section D: Counterfactual Reasoning

### 18. How are unit-level counterfactuals calculated?
`backend/causal/counterfactual.py` implements Pearl's exact 3-step procedure for a single observed machine record:
1. **Abduction:** Analytically inverts continuous structural equations to recover $(\hat{\varepsilon}_L, \hat{\varepsilon}_V, \hat{\varepsilon}_T)$. For the binary outcome `failure`, computes exact Bayesian importance weights over $\varepsilon_F \sim \mathcal{N}(0, 0.35^2)$ given $F_{\text{obs}}$, then draws exact conditional truncated uniform $U_F \mid (F_{\text{obs}}, \varepsilon_F)$ ($U_F \sim \text{Uniform}(0, p_F)$ if $F=1$; $\text{Uniform}(p_F, 1)$ if $F=0$).
2. **Action:** Applies `do(X = x)` graph surgery.
3. **Prediction:** Propagates forward in topological order using the abducted continuous noise and posterior $(\varepsilon_F, U_F)$ draws to estimate $P(F_{\text{do}(X=x)} = 1 \mid \text{evidence})$.

### 19. Why use importance weighting + truncated uniform sampling instead of naive rejection sampling for binary abduction?
If an observed machine has a rare failure ($p_F \approx 0.01$ yet $F_{\text{obs}} = 1$), naive rejection sampling rejects ~99% of draws and can starve. Exact importance weighting on $\varepsilon_F$ paired with exact conditional truncated uniform $U_F$ preserves the exact Bayesian posterior while running in **`3.28 ms`** mean (`n_mc = 2,000`).

### 20. How did you verify that your counterfactual engine obeys Pearl's axioms?
`benchmark_counterfactual_consistency()` tests 30 observed machines (15 failed, 15 normal):
- **Identity axiom (`do(L = L_obs)`):** Max continuous sensor error = **`0.0`**, exact factual outcome recovery = **`100%` (`30/30`)**.
- **Upstream invariance (`do(T = 55°C)`):** Max upstream sensor error = **`0.0`**.
- **Monotonicity:** Cooling to `55°C` lowers failure probability (`-0.466` mean delta); overheating to `130°C` raises it (`+0.481` mean delta).

### 21. What happens in counterfactual abduction if a sensor is clipped at its physical boundary?
When an observed continuous sensor sits at its min/max clipping boundary (e.g., `temperature = 150.0 °C` or `lubrication_level = 0.05`), exact additive noise inversion is only partially identifiable. `run_counterfactual()` detects this automatically, populates `boundary_censored_variables`, and displays an explicit warning banner in the dashboard.

---

## Section E: Uncertainty Quantification

### 22. How is uncertainty quantified across the system?
Every uncertainty bound is calculated from resampling or posterior simulation—never fabricated:
- **Interventions:** Paired percentile nonparametric bootstrap (`_paired_bootstrap_cis`, default `n_bootstrap = 500`, `ci_level = 0.95`) over `(F_base, F_do)` pairs.
- **Counterfactuals:** 400-replicate bootstrap over the `n_mc_samples` posterior draws (`95%` MC uncertainty interval).
- **Discovery:** Undirected Markov-equivalence edges, orientation conflicts, and borderline p-values (`[borderline_ratio * alpha, alpha)`).

### 23. Have you empirically verified your confidence interval coverage?
Yes. In `docs/BENCHMARK_REPORT.md`, we compared 95% paired bootstrap CIs against a high-precision `n = 200,000` true population ATE across `30` independent seeds (`n = 2,000`, `n_bootstrap = 200`) for all 5 intervenable levers. Empirical coverage ranged from `86.7%` to `96.7%` with a mean of **`92.7%`** (`139/150` trials) and `|Bias| <= 0.0012`.

### 24. What does your confidence interval NOT capture?
As documented in `InterventionEffect.limitations` and `docs/KNOWN_LIMITATIONS.md`, bootstrap and Monte Carlo CIs capture finite-sample simulation and stochastic outcome variance—they do **not** capture structural model misspecification or unmeasured confounders.

---

## Section F: Engineering, Robustness & Limitations

### 25. How fast is CausalTwin at scale?
Measured on Apple M4 Pro (14 cores, 48 GB RAM, Python 3.12.16):
- At `n = 10,000`: data generation `1.26 ms`, PC-Stable discovery `13.62 ms`, intervention + 300 bootstrap CIs `11.40 ms`.
- At `n = 50,000`: data generation `4.65 ms`, PC-Stable discovery `35.75 ms`, intervention + 300 bootstrap CIs `48.79 ms`.
- Unit-level counterfactual (`n_mc = 2,000`): mean `3.28 ms`, p95 `3.44 ms`.

### 26. What happens if someone uploads a corrupt CSV, NaN values, or a zero-failure dataset?
- Missing/extra columns, NaN/inf values, boolean columns, or out-of-range numbers are rejected by `validate_dataset()` with HTTP `400` and a clear error message.
- Zero-failure datasets (`failure == 0` everywhere) are handled gracefully by `diagnose_failure_drivers()` (finite `0.0` correlations, zero SciPy warnings) and `estimate_intervention_effect()` (no divide-by-zero), while `discover_causal_structure()` honestly raises `IndependenceTestError` (HTTP `400`) because correlation with a constant column is undefined.

### 27. Is this validated on real factory data?
No—and we explicitly disclose this in every report, slide, and dashboard caveat. All benchmarks and interventions use a documented synthetic industrial SCM (`model_source="reference_scm"`). Applying CausalTwin to a real plant would require calibrating domain-specific structural equations from plant telemetry and/or controlled maintenance trials.

### 28. Why does the backend use in-memory state instead of a database?
For hackathon reproducibility and zero-setup local execution (`pip install -r requirements.txt` -> `uvicorn`), `SessionState` stores the active DataFrame in process memory. Moving to production would require persistent storage (e.g., Postgres/TimescaleDB) and per-session isolation.

### 29. Why didn't you use a heavy frontend build pipeline (React/Vite)?
A zero-build vanilla HTML/CSS/JS + Plotly.js dashboard served directly by FastAPI eliminates Node.js build dependencies, starts in <1 second from a fresh Python 3.12 venv, and keeps the full stack reproducible with a single `uvicorn` command.

### 30. What is the single most important next step to deploy CausalTwin in a real industrial plant?
Replacing the fixed synthetic structural equations with a **temporal, semi-parametric causal pipeline**: (1) lagged time-series discovery (e.g., PCMCI with physical tier constraints + kernel independence tests) to capture feedback loops like `temperature(t) -> lubrication(t+1)`, and (2) learned structural equations calibrated on plant maintenance logs with cost-aware, soft-intervention optimization.
