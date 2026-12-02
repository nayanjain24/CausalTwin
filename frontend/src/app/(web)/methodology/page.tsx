import Link from "next/link";
import { Metadata } from "next";
import { FloatingMenu } from "@/components/floating-menu";
import { buttonVariants } from "@/components/ui/button";
import { ArrowRight, FlaskConical } from "lucide-react";

export const metadata: Metadata = {
  title: "Causal Methodology",
  description:
    "Mathematical foundations of CausalTwin: PC-Stable causal discovery, Structural Causal Models, Pearl do-operator interventions, and unit-level counterfactuals.",
};

export default function MethodologyPage() {
  return (
    <>
      <div className="container mx-auto max-w-4xl py-14 space-y-12">
        <header className="space-y-4 border-b border-slate-200 pb-8">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Scientific Foundations
          </p>
          <h1 className="font-serif text-4xl md:text-5xl font-bold text-slate-900">
            Causal Methodology
          </h1>
          <p className="text-base md:text-lg text-slate-600 leading-relaxed">
            CausalTwin implements Pearl&apos;s three-level causal hierarchy for
            industrial reliability analysis — strictly separating observational
            statistics from interventional and counterfactual claims.
          </p>
        </header>

        <section className="space-y-4">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            1. Structural Causal Model (SCM)
          </h2>
          <p className="text-sm md:text-base text-slate-700 leading-relaxed">
            An industrial asset is represented as a Structural Causal Model{" "}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">
              M = (U, V, F, P(U))
            </code>{" "}
            over 7 physical variables and 16 directed edges: exogenous root
            factors (<code className="text-xs">machine_age</code>,{" "}
            <code className="text-xs">maintenance_quality</code>,{" "}
            <code className="text-xs">operating_pressure</code>), mediating
            condition (<code className="text-xs">lubrication_level</code>),
            physical sensors (<code className="text-xs">vibration</code>,{" "}
            <code className="text-xs">temperature</code>), and the failure event
            (<code className="text-xs">failure</code>).
          </p>
          <div className="rounded-xl border border-slate-200 bg-slate-900 text-slate-100 p-5 font-mono text-xs space-y-2 overflow-x-auto">
            <p>
              Lub = 0.32 + 0.58·Maint - 0.14·(Age/20)^1.5 - 0.012·(Press - 6) +
              ε_L
            </p>
            <p>
              Vib = 1.20 + 2.60·(Age/20)^2 + 4.80·exp(-3.80·Lub) +
              0.35·(Press-4) - 1.10·Maint + 0.18·(1-Lub)·Press + ε_V
            </p>
            <p>
              Temp = 42.0 + 3.20·Press + 28.0·(1-Lub)^2 + 2.80·Vib + 0.45·Age +
              1.40·(1-Lub)·Press + ε_T
            </p>
            <p>
              P(Fail = 1) = σ(-1.65 + f_T(Temp) + f_V(Vib) + f_P(Press) +
              f_L(Lub) + 0.05·(Age-10))
            </p>
          </div>
          <p className="text-xs text-slate-500">
            A single authoritative implementation of these deterministic mean
            and failure-logit equations lives in{" "}
            <code>backend/causal/intervention.py</code> and is shared by data
            generation, intervention simulation, counterfactual abduction, and
            diagnostics.
          </p>
        </section>

        <section className="space-y-4">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            2. Observational Causal Discovery (PC-Stable)
          </h2>
          <p className="text-sm md:text-base text-slate-700 leading-relaxed">
            Given observational telemetry, CausalTwin runs the order-independent{" "}
            <strong>PC-Stable</strong> algorithm with conditional independence
            testing via Spearman or Pearson partial correlation with
            Fisher-Z transformation (configurable significance level{" "}
            <code>α</code>, default <code>0.01</code>).
          </p>
          <ul className="list-disc pl-5 space-y-2 text-sm text-slate-700">
            <li>
              <strong>Skeleton Discovery:</strong> Starts from a complete
              undirected graph and removes edges <code>(X, Y)</code> whenever{" "}
              <code>X ⊥ Y | S</code> for a conditioning set <code>S</code> of
              increasing cardinality.
            </li>
            <li>
              <strong>V-Structure Orientation:</strong> Orients unshielded
              colliders <code>X → Z ← Y</code> when <code>Z ∉ sep(X, Y)</code>.
            </li>
            <li>
              <strong>Meek Rules (R1–R3):</strong> Propagates forced
              orientations without creating cycles or new v-structures. Edges
              whose direction is unidentifiable from observational data alone
              remain explicitly marked as <strong>undirected</strong>.
            </li>
            <li>
              <strong>Optional Domain Tier Constraints:</strong> Users may
              optionally enable physical tier ordering (exogenous → sensors →
              failure) to resolve remaining undirected edges; results are
              labeled accordingly.
            </li>
          </ul>
        </section>

        <section className="space-y-4">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            3. Interventions via Pearl&apos;s do-Operator
          </h2>
          <p className="text-sm md:text-base text-slate-700 leading-relaxed">
            Evaluating an operational fix such as{" "}
            <code>do(lubrication = 0.90)</code> is fundamentally different from
            conditioning on <code>lubrication = 0.90</code>. CausalTwin
            performs <strong>graph mutilation</strong>: incoming structural
            edges into the intervened variable are severed, its value is fixed
            to the target level, and all downstream equations are recomputed
            across the fleet.
          </p>
          <p className="text-sm md:text-base text-slate-700 leading-relaxed">
            Uncertainty is quantified via nonparametric bootstrap resampling
            (default <code>300</code> resamples), returning the point estimate
            for baseline failure rate, intervened failure rate, Average
            Treatment Effect (ATE), relative risk reduction, and 95% confidence
            intervals.
          </p>
        </section>

        <section className="space-y-4">
          <h2 className="font-serif text-2xl font-bold text-slate-900">
            4. Unit-Level Counterfactuals (Abduction → Action → Prediction)
          </h2>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
              <p className="font-mono text-xs font-semibold text-slate-500">
                STEP 1
              </p>
              <h3 className="font-serif font-bold text-slate-900">Abduction</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Recover the specific unit&apos;s exogenous noise terms{" "}
                <code>ε_Lub, ε_T, ε_P, ε_V</code> by inverting the structural
                equations against the unit&apos;s observed telemetry.
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
              <p className="font-mono text-xs font-semibold text-slate-500">
                STEP 2
              </p>
              <h3 className="font-serif font-bold text-slate-900">Action</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Apply the counterfactual intervention <code>do(X = x&apos;)</code>{" "}
                while keeping all non-descendant variables and abducted noise
                terms strictly invariant.
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
              <p className="font-mono text-xs font-semibold text-slate-500">
                STEP 3
              </p>
              <h3 className="font-serif font-bold text-slate-900">
                Prediction
              </h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Propagate downstream equations forward to compute the unit&apos;s
                counterfactual sensor readings, failure probability, and
                preventability estimate.
              </p>
            </div>
          </div>
        </section>

        <section className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <h2 className="font-serif text-xl font-bold text-slate-900">
            Verified Benchmark Evidence (Synthetic Ground-Truth SCM)
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500">
                  <th className="py-2 pr-4 font-semibold">Evaluation Suite</th>
                  <th className="py-2 pr-4 font-semibold">Metric</th>
                  <th className="py-2 font-semibold">Measured Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                <tr>
                  <td className="py-2.5 pr-4 font-medium">
                    PC-Stable Discovery (n=10,000)
                  </td>
                  <td className="py-2.5 pr-4">
                    Precision / Recall / F1 (Spearman)
                  </td>
                  <td className="py-2.5 font-mono">1.000 / 0.688 / 0.815</td>
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-medium">
                    PC-Stable Discovery (n=50,000)
                  </td>
                  <td className="py-2.5 pr-4">F1 (Spearman / Pearson)</td>
                  <td className="py-2.5 font-mono">0.867 / 0.897</td>
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-medium">
                    Orientation Accuracy
                  </td>
                  <td className="py-2.5 pr-4">Unguided / Tier-Constrained</td>
                  <td className="py-2.5 font-mono">0.625–0.875 / 0.900</td>
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-medium">
                    Intervention Bootstrap CIs
                  </td>
                  <td className="py-2.5 pr-4">
                    95% Coverage (30 seeds × 5 levers)
                  </td>
                  <td className="py-2.5 font-mono">
                    92.67% (|Bias| ≤ 0.0012)
                  </td>
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-medium">
                    Counterfactual Axioms (30 units)
                  </td>
                  <td className="py-2.5 pr-4">
                    Identity &amp; Upstream Invariance Error
                  </td>
                  <td className="py-2.5 font-mono">0.0 / 0.0 (100% exact)</td>
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-medium">
                    Failure Calibration (Separate)
                  </td>
                  <td className="py-2.5 pr-4">ROC-AUC / Brier / 10-bin ECE</td>
                  <td className="py-2.5 font-mono">0.8574 / 0.0507 / 0.0049</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <div className="flex flex-wrap gap-3">
          <Link href="/studio" className={buttonVariants()}>
            <FlaskConical className="mr-2 h-4 w-4" />
            Try in CausalTwin Studio
          </Link>
          <Link
            href="/architecture"
            className={buttonVariants({ variant: "outline" })}
          >
            View System Architecture
            <ArrowRight className="ml-1.5 h-4 w-4" />
          </Link>
        </div>
      </div>
      <FloatingMenu />
    </>
  );
}
