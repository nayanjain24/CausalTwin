"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  Cell,
} from "recharts";

export function HealthTierBarChart({
  tiers,
}: {
  tiers: { nominal: number; elevated: number; critical: number };
}) {
  const data = [
    { name: "Nominal (<15%)", count: tiers.nominal, fill: "#10b981" },
    { name: "Elevated (15-35%)", count: tiers.elevated, fill: "#f59e0b" },
    { name: "Critical (≥35%)", count: tiers.critical, fill: "#ef4444" },
  ];

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
          <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
          <Tooltip />
          <Bar dataKey="count" radius={[6, 6, 0, 0]}>
            {data.map((entry) => (
              <Cell key={entry.name} fill={entry.fill} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function InterventionComparisonChart({
  items,
}: {
  items: Array<{
    scenario_name: string;
    baseline_failure_prob: number;
    interventional_failure_prob: number;
    risk_reduction_pct: number;
  }>;
}) {
  const data = items.map((item) => ({
    name:
      item.scenario_name.length > 22
        ? `${item.scenario_name.slice(0, 20)}…`
        : item.scenario_name,
    Baseline: Number((item.baseline_failure_prob * 100).toFixed(2)),
    Interventional: Number((item.interventional_failure_prob * 100).toFixed(2)),
  }));

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 10 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} />
          <YAxis
            unit="%"
            tick={{ fontSize: 11, fill: "#475569" }}
          />
          <Tooltip formatter={(val) => `${val}%`} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          <Bar dataKey="Baseline" fill="#94a3b8" radius={[4, 4, 0, 0]} />
          <Bar dataKey="Interventional" fill="#0f172a" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function CounterfactualComparisonChart({
  factualProb,
  counterfactualProb,
}: {
  factualProb: number;
  counterfactualProb: number;
}) {
  const data = [
    {
      state: "Factual (Observed)",
      Probability: Number((factualProb * 100).toFixed(2)),
      fill: "#dc2626",
    },
    {
      state: "Counterfactual (Post-do)",
      Probability: Number((counterfactualProb * 100).toFixed(2)),
      fill: "#0f172a",
    },
  ];

  return (
    <div className="h-52 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
          <XAxis dataKey="state" tick={{ fontSize: 11, fill: "#475569" }} />
          <YAxis unit="%" domain={[0, 100]} tick={{ fontSize: 11, fill: "#475569" }} />
          <Tooltip formatter={(val) => `${val}%`} />
          <Bar dataKey="Probability" radius={[6, 6, 0, 0]}>
            {data.map((entry) => (
              <Cell key={entry.state} fill={entry.fill} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
