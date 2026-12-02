# CausalTwin — Causal Discovery Engine

**Modules:**
- `backend/causal/independence.py` — Fisher-Z conditional independence testing (`spearman_fisher_z` and `pearson_fisher_z`).
- `backend/causal/discovery.py` — Order-independent PC-Stable causal discovery algorithm, Meek orientation rules (R1–R3), and post-hoc evaluation against the documented ground truth.

---

## 1. Algorithm & Independence Test Selected

### Algorithm: PC-Stable (Colombo & Maathuis, 2014) + Meek Rules (R1–R3)
CausalTwin implements the **PC-Stable** constraint-based causal discovery algorithm, which estimates a **Completed Partially Directed Acyclic Graph (CPDAG)** strictly from observational data without accessing the reference graph:

1. **Skeleton Discovery (Order-Independent):** Begins with a complete undirected graph over all observed variables and iteratively removes edge `(X, Y)` whenever a conditioning subset $S$ is found such that $X \perp Y \mid S$ at significance level $\alpha$. Adjacency lists are frozen at the start of each conditioning level $|S| = \ell$, eliminating variable-order dependence.
2. **V-Structure Orientation:** For every unshielded triple `X - Z - Y` (where `X` and `Y` are not adjacent), if `Z` is not in the recorded separating set `sepset(X, Y)`, PC proposes `X -> Z <- Y`. If two v-structures propose conflicting directions on the same edge, the edge is kept **undirected** and explicitly flagged in `conflicted_edges` / `uncertain_edges`.
3. **Meek Rules (R1–R3):** Propagates additional logically forced edge orientations that avoid creating new v-structures or directed cycles. All remaining edges whose orientation cannot be uniquely determined from the Markov equivalence class stay **undirected (`X --- Y`)**.

### Conditional Independence Tests
Two Fisher-Z tests are provided in `backend/causal/independence.py`:
- **`spearman_fisher_z` (default):** Rank-transforms each variable before computing partial correlations via precision-matrix inversion and applying the Fisher-Z test. More robust to monotonic nonlinear relationships than raw Pearson, while remaining an asymptotic approximation for interaction terms and binary thresholded outcomes.
- **`pearson_fisher_z`:** Standard linear-Gaussian Fisher-Z partial correlation test. Assumes linear structural equations and multivariate Gaussian errors; included for transparent comparison and linear-Gaussian benchmarking.

---

## 2. Core Assumptions

1. **Causal Markov Condition:** Each variable is conditionally independent of its non-descendants given its causal parents.
2. **Faithfulness:** All conditional independencies observed in the data correspond to d-separation in the true DAG.
3. **Causal Sufficiency:** No unmeasured (hidden) confounders influence two or more observed variables.
4. **Acyclicity:** The underlying industrial failure process has no simultaneous directed feedback cycles.
5. **Parametric / Distributional Approximation:** `pearson_fisher_z` strictly assumes linear-Gaussian mechanisms; `spearman_fisher_z` relaxes linearity to monotonic transformations but does **not** fully capture non-monotonic interactions or sharp binary thresholds.

---

## 3. Evaluation Methodology

Discovery runs strictly on the observational DataFrame (`discover_causal_structure(df)` has zero access to the reference DAG). Only **after** discovery completes does `evaluate_discovery_against_ground_truth(result, reference_graph)` compare the estimated CPDAG (`provenance="estimated"`) against the 7-node, 16-edge reference DAG (`provenance="reference"`).

Reported metrics:
- **Skeleton Precision, Recall, and F1** (undirected adjacency recovery)
- **False Positive Edges** and **Missed Edges**
- **Orientation Accuracy (where identifiable):** $\frac{\text{Correctly Oriented}}{\text{Correctly Oriented} + \text{Reversed}}$ among true-positive skeleton edges that PC oriented
- **Uncertain / Unoriented Edges:** Edges left undirected due to Markov equivalence, orientation conflicts, or borderline p-values

---

## 4. Actual Experimental Results

### 4.1 Baseline Comparison (`n = 10,000`, `seed = 42`, `alpha = 0.01`)

| Independence Test | Discovered Skeleton | TP | FP | Missed | Precision | Recall | F1 | Correctly Oriented | Reversed | Unoriented (True) | Orientation Accuracy | Uncertain Edges |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `spearman_fisher_z` | 11 | 11 | 0 | 5 | **1.000** | **0.688** | **0.815** | 5 | 3 | 3 | 0.625 | 3 |
| `pearson_fisher_z` | 9 | 9 | 0 | 7 | **1.000** | 0.563 | 0.720 | 5 | 2 | 2 | 0.714 | 2 |

#### Discovered CPDAG (`spearman_fisher_z`, `n = 10,000`, `seed = 42`)
- **Directed edges (8):**
  - Correct (5): `maintenance_quality --> lubrication_level`, `lubrication_level --> vibration`, `machine_age --> temperature`, `machine_age --> vibration`, `operating_pressure --> temperature`
  - Reversed (3): `failure --> machine_age`, `failure --> vibration`, `temperature --> vibration`
- **Undirected / orientation-conflict edges (3):**
  - `failure --- temperature`, `lubrication_level --- machine_age`, `lubrication_level --- temperature`
- **Missed true edges (5):**
  - `failure -- lubrication_level`, `failure -- operating_pressure`, `lubrication_level -- operating_pressure`, `maintenance_quality -- vibration`, `operating_pressure -- vibration`
- **False positive edges (0):** None.

### 4.2 Multi-Seed Stability (`n = 10,000`, `spearman_fisher_z`, `alpha = 0.01`)

| Seed | Discovered | TP | FP | Missed | Precision | Recall | F1 | Correctly Oriented | Reversed | Unoriented (True) | Orientation Accuracy | Uncertain |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `42` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 5 | 3 | 3 | 0.625 | 3 |
| `101` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 7 | 3 | 1 | 0.700 | 0 |
| `202` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 7 | 3 | 1 | 0.700 | 1 |
| `303` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 7 | 1 | 3 | 0.875 | 3 |
| `404` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 7 | 2 | 2 | 0.778 | 2 |

Skeleton recovery is completely stable across all 5 seeds (`TP = 11, FP = 0, F1 = 0.815`), while orientation accuracy ranges from `0.625` to `0.875` depending on finite-sample separating sets.

### 4.3 Sample-Size Scaling (`seed = 42`, `spearman_fisher_z`, `alpha = 0.01`)

| Sample Size ($n$) | Discovered | TP | FP | Missed | Precision | Recall | F1 | Correctly Oriented | Reversed | Unoriented (True) | Orientation Accuracy | Uncertain |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `500` | 6 | 6 | 0 | 10 | 1.000 | 0.375 | 0.545 | 4 | 0 | 2 | 1.000 | 2 |
| `2,000` | 8 | 8 | 0 | 8 | 1.000 | 0.500 | 0.667 | 4 | 3 | 1 | 0.571 | 2 |
| `10,000` | 11 | 11 | 0 | 5 | 1.000 | 0.688 | 0.815 | 5 | 3 | 3 | 0.625 | 3 |
| `25,000` | 13 | 12 | 1 | 4 | 0.923 | 0.750 | 0.828 | 10 | 2 | 0 | 0.833 | 2 |

---

## 5. Known Limitations & Why Full Recovery Fails on This System

1. **Binary Thresholded Outcome (`failure`):** Because `failure` is rare (~6.77%) and driven by piecewise-quadratic/hinge thresholds (`max(0, T - 95)^2`, `max(0, P - 8.5)`, `max(0, 0.35 - L)`), global rank partial correlations understate threshold-only effects, causing `failure -- operating_pressure` and `failure -- lubrication_level` to be missed at `n = 10,000`.
2. **Error Cascading into V-Structure Reversals:** Missing edges around `failure` create spurious unshielded triples, which is why PC occasionally orients `failure --> vibration` or `failure --> machine_age` backwards. In real industrial deployments, temporal ordering (or domain tier constraints forbidding an outcome from causing age/sensors) or nonlinear/kernel independence tests (e.g., KCI / HSIC) would be needed to prevent physically impossible reversals.
3. **Nonlinear Interactions Under Collider Conditioning:** In `temperature`, `operating_pressure` and `vibration` both feed into a nonlinear interaction with `lubrication_level`. Conditioning on `temperature` using linear/rank partial correlation can imperfectly residualize the nonlinear terms, causing true edges like `operating_pressure -- vibration` to be pruned.
4. **Markov Equivalence & Hidden Confounders:** Even with infinite linear-Gaussian data, observational PC can only recover the Markov equivalence class (CPDAG) and assumes causal sufficiency (no hidden confounders). Observational correlation and partial correlation never by themselves constitute proof of causation.
