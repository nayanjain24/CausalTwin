# CausalTwin — Innovation & Differentiation

**Competition:** SpectoV SNH'26 — Challenge SNH-AI-01 (*AI That Discovers Why a System Is Failing*)

---

## 1. Four Distinct Analytical Layers (And Why Confusing Them Fails)

Many industrial AI prototypes blur correlation, causation, and simulation into a single opaque "root-cause score." CausalTwin enforces clean mathematical boundaries between four distinct capabilities:

| Layer | Question Answered | Mathematical Object | CausalTwin Implementation |
| :--- | :--- | :--- | :--- |
| **1. Failure Prediction** | *Will this machine fail if we do nothing?* | $P(F = 1 \mid X = x)$ | Structural probability evaluation (`compute_row_structural_probabilities`; `ROC-AUC = 0.8574`, `ECE = 0.0049`). |
| **2. Causal Discovery** | *What causal structure is identifiable from observational data alone?* | Markov Equivalence Class (CPDAG) | PC-Stable + Meek R1–R3 (`discover_causal_structure`, `provenance="estimated"`), marking unoriented and conflicted edges explicitly. |
| **3. Intervention (`do`)** | *How does fleet failure risk change if we force $X := x$?* | $P(F = 1 \mid \text{do}(X = x))$, ATE, RR% | Pearl graph surgery on `IndustrialSCM` with common random numbers and paired bootstrap 95% CIs (`estimate_intervention_effect`). |
| **4. Counterfactuals** | *Would this specific failed machine have survived had we intervened?* | $P(F_{\text{do}(X=x)} = 1 \mid X_{\text{obs}}, F_{\text{obs}})$ | Pearl 3-step `Abduction -> Action -> Prediction` (`run_counterfactual`) preserving abducted unit noise with 95% MC CIs. |

---

## 2. Actual Technical Contributions (Verified in Code)

Rather than claiming novel causal theory—CausalTwin builds faithfully on Pearl's SCM framework (2009), Colombo & Maathuis's PC-Stable (2014), and Meek's orientation rules (1995)—the project's actual engineering and scientific contributions are:

1. **End-to-End 3-Rung Industrial Integration:** Unifies observational discovery (Rung 1), `do(X = x)` fleet interventions (Rung 2), and unit-level Pearl counterfactuals (Rung 3) inside a single coherent Python/FastAPI/Plotly application backed by one authoritative SCM (eliminating generator/SCM drift).
2. **Enforced Scientific Honesty in UI & API:**
   - Strictly separates `provenance="reference"` from `provenance="estimated"`.
   - Explicitly flags unoriented Markov-equivalence edges, orientation conflicts, collider-bias pairs, and counterfactual boundary censoring instead of silently forcing deterministic outputs.
   - Surfaces live **observational vs. interventional contrast** directly in the simulator (demonstrating ~35% confounding bias when comparing $P(F=1 \mid T \approx 65^\circ\text{C})$ against $P(F=1 \mid \text{do}(T=65^\circ\text{C}))$).
3. **Calibrated, Empirically Verified Uncertainty:** Computes paired percentile bootstrap CIs (verified at `92.7%` empirical coverage across 150 trials) and exact importance-weighted Bayesian posterior draws for binary failure counterfactual abduction (`100%` identity-axiom recovery, `3.28 ms` mean latency).
4. **Millisecond-Scale Interactive Performance & Reproducibility:** Handles `50,000` observations in `< 50 ms` per operation, passes `64 / 64` automated tests in a fresh clean-clone Python 3.12 environment, and ships with a zero-build dark industrial dashboard.

---

## 3. What We Explicitly Do NOT Claim

- We do **not** claim novel causal discovery algorithms or theoretical breakthroughs beyond PC-Stable + Meek R1–R3.
- We do **not** claim live factory validation or production customer deployments; all interventional and counterfactual results are validated on the documented synthetic `reference_scm`.
- We do **not** claim that observational discovery alone recovers structural equations or eliminates hidden confounding.
