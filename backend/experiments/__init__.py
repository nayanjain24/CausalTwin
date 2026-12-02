"""Reproducible benchmarking and demonstration experiment harnesses for CausalTwin.

Uses PEP 562 lazy module attribute loading so ``python -m backend.experiments.demos``
and ``python -m backend.experiments.benchmarks`` execute cleanly without ``runpy``
double-import warnings while preserving all top-level package imports.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

_BENCHMARK_EXPORTS = {
    "CounterfactualConsistencySummary",
    "CoverageBenchmarkRow",
    "DiscoveryBenchmarkRow",
    "PredictionMetrics",
    "benchmark_causal_discovery",
    "benchmark_counterfactual_consistency",
    "benchmark_failure_prediction",
    "benchmark_intervention_and_ci_coverage",
    "benchmark_performance",
    "run_all_benchmarks",
}

_DEMO_EXPORTS = {
    "DEMO_SCENARIOS",
    "run_demo_scenarios",
}

__all__ = sorted(_BENCHMARK_EXPORTS | _DEMO_EXPORTS)


def __getattr__(name: str) -> Any:
    if name in _BENCHMARK_EXPORTS:
        mod = import_module("backend.experiments.benchmarks")
        return getattr(mod, name)
    if name in _DEMO_EXPORTS:
        mod = import_module("backend.experiments.demos")
        return getattr(mod, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
