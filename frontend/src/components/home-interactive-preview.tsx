"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { Tilt3D } from "@/components/ui/tilt-3d";
import { cn } from "@/lib/utils";
import { ArrowRight, FlaskConical, SlidersHorizontal } from "lucide-react";

type NodeInfo = {
  id: string;
  label: string;
  tier: "Exogenous Root" | "Mediating Control" | "Physical Sensor" | "Outcome";
  x: number;
  y: number;
  equation: string;
  description: string;
};

const NODES: NodeInfo[] = [
  {
    id: "machine_age",
    label: "Machine Age",
    tier: "Exogenous Root",
    x: 90,
    y: 60,
    equation: "machine_age ∈ [0, 20] years",
    description:
      "Service age in years; degrades lubrication, raises baseline vibration, heat, and failure risk.",
  },
  {
    id: "maintenance_quality",
    label: "Maintenance",
    tier: "Exogenous Root",
    x: 90,
    y: 165,
    equation: "maintenance_quality ∈ [0, 1] score",
    description:
      "Preventive service execution quality; directly sustains lubrication and reduces mechanical vibration.",
  },
  {
    id: "operating_pressure",
    label: "Pressure",
    tier: "Exogenous Root",
    x: 90,
    y: 270,
    equation: "operating_pressure ∈ [1, 12] bar",
    description:
      "Hydraulic/process load driving thermal stress, vibration, lubrication film load, and over-pressure failure.",
  },
  {
    id: "lubrication_level",
    label: "Lubrication",
    tier: "Mediating Control",
    x: 295,
    y: 165,
    equation:
      "Lub = 0.32 + 0.58·Maint - 0.14·(Age/20)^1.5 - 0.012·(Press - 6) + ε_L",
    description:
      "Film health index (0.05–1.0) mediating maintenance and load into vibration, temperature, and direct seizure risk.",
  },
  {
    id: "vibration",
    label: "Vibration",
    tier: "Physical Sensor",
    x: 495,
    y: 95,
    equation:
      "Vib = 1.20 + 2.6·(Age/20)^2 + 4.8·exp(-3.8·Lub) + 0.35·(Press-4) - 1.1·Maint + 0.18·(1-Lub)·Press + ε_V",
    description:
      "RMS vibration velocity (mm/s) with nonlinear lubrication decay and pressure interaction.",
  },
  {
    id: "temperature",
    label: "Temperature",
    tier: "Physical Sensor",
    x: 495,
    y: 235,
    equation:
      "Temp = 42 + 3.2·Press + 28·(1-Lub)^2 + 2.8·Vib + 0.45·Age + 1.4·(1-Lub)·Press + ε_T",
    description:
      "Housing/bearing temperature (°C) driven by pressure, friction vibration, age, and lubrication loss.",
  },
  {
    id: "failure",
    label: "Machine Failure",
    tier: "Outcome",
    x: 700,
    y: 165,
    equation:
      "P(Fail=1) = σ(-1.65 + f_T(Temp) + f_V(Vib) + f_P(Press) + f_L(Lub) + 0.05·(Age-10))",
    description:
      "Binary failure event with nonlinear threshold stress terms for temperature (>95°C), vibration (>5.5 mm/s), pressure (>8.5 bar), and lubrication (<0.35).",
  },
];

const EDGES: Array<[string, string]> = [
  ["machine_age", "lubrication_level"],
  ["machine_age", "vibration"],
  ["machine_age", "temperature"],
  ["machine_age", "failure"],
  ["maintenance_quality", "lubrication_level"],
  ["maintenance_quality", "vibration"],
  ["operating_pressure", "lubrication_level"],
  ["operating_pressure", "vibration"],
  ["operating_pressure", "temperature"],
  ["operating_pressure", "failure"],
  ["lubrication_level", "vibration"],
  ["lubrication_level", "temperature"],
  ["lubrication_level", "failure"],
  ["vibration", "temperature"],
  ["vibration", "failure"],
  ["temperature", "failure"],
];

function sigmoid(x: number) {
  return 1 / (1 + Math.exp(-x));
}

function deterministicScmResponse(params: {
  machineAge: number;
  maintenanceQuality: number;
  operatingPressure: number;
  lubricationOverride: number | null;
}) {
  const { machineAge, maintenanceQuality, operatingPressure, lubricationOverride } =
    params;
  const rawLub =
    0.32 +
    0.58 * maintenanceQuality -
    0.14 * Math.pow(machineAge / 20.0, 1.5) -
    0.012 * (operatingPressure - 6.0);
  const lub =
    lubricationOverride !== null
      ? lubricationOverride
      : Math.min(1.0, Math.max(0.05, rawLub));

  const vib = Math.min(
    25.0,
    Math.max(
      0.1,
      1.2 +
        2.6 * Math.pow(machineAge / 20.0, 2) +
        4.8 * Math.exp(-3.8 * lub) +
        0.35 * (operatingPressure - 4.0) -
        1.1 * maintenanceQuality +
        0.18 * (1.0 - lub) * operatingPressure
    )
  );

  const temp = Math.min(
    150.0,
    Math.max(
      20.0,
      42.0 +
        3.2 * operatingPressure +
        28.0 * Math.pow(1.0 - lub, 2) +
        2.8 * vib +
        0.45 * machineAge +
        1.4 * (1.0 - lub) * operatingPressure
    )
  );

  const logit =
    -1.65 +
    0.085 * (temp - 90.0) +
    0.0022 * Math.pow(Math.max(0.0, temp - 95.0), 2) +
    0.45 * (vib - 4.5) +
    0.08 * Math.pow(Math.max(0.0, vib - 5.5), 2) +
    0.25 * Math.max(0.0, operatingPressure - 8.5) +
    2.2 * Math.max(0.0, 0.35 - lub) +
    0.05 * (machineAge - 10.0);

  return { prob: sigmoid(logit), lub, vib, temp };
}

export function HomeInteractivePreview() {
  const [selectedNodeId, setSelectedNodeId] =
    useState<string>("lubrication_level");
  const [machineAge, setMachineAge] = useState<number>(14);
  const [operatingPressure, setOperatingPressure] = useState<number>(9.2);
  const [maintenanceQuality, setMaintenanceQuality] = useState<number>(0.25);
  const [doLubrication, setDoLubrication] = useState<number>(0.88);

  const selectedNode = useMemo(
    () => NODES.find((n) => n.id === selectedNodeId) ?? NODES[3],
    [selectedNodeId]
  );

  const baseline = useMemo(
    () =>
      deterministicScmResponse({
        machineAge,
        maintenanceQuality,
        operatingPressure,
        lubricationOverride: null,
      }),
    [machineAge, maintenanceQuality, operatingPressure]
  );

  const intervened = useMemo(
    () =>
      deterministicScmResponse({
        machineAge,
        maintenanceQuality,
        operatingPressure,
        lubricationOverride: doLubrication,
      }),
    [machineAge, maintenanceQuality, operatingPressure, doLubrication]
  );

  const riskDelta = intervened.prob - baseline.prob;

  return (
    <div className="grid gap-8 lg:grid-cols-12">
      {/* Interactive DAG Preview */}
      <Tilt3D maxTilt={3.5} scale={1.006} className="lg:col-span-7">
      <div className="h-full rounded-2xl border border-slate-200 bg-white p-6 shadow-sm flex flex-col justify-between gap-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Interactive Reference DAG
            </p>
            <h3 className="font-serif text-xl font-bold text-slate-900">
              7-Variable, 16-Edge Industrial Structural Causal Model
            </h3>
          </div>
          <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700">
            Click any node to inspect equation
          </span>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-100 bg-slate-50/70 p-2">
          <svg
            viewBox="0 0 790 330"
            className="w-full min-w-[600px] h-auto"
            role="img"
            aria-label="CausalTwin 7-variable industrial causal graph"
          >
            <defs>
              <marker
                id="ct-arrow"
                viewBox="0 0 10 10"
                refX="9"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto-start-reverse"
              >
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
              </marker>
              <marker
                id="ct-arrow-active"
                viewBox="0 0 10 10"
                refX="9"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto-start-reverse"
              >
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#0f172a" />
              </marker>
            </defs>

            {EDGES.map(([srcId, dstId]) => {
              const src = NODES.find((n) => n.id === srcId)!;
              const dst = NODES.find((n) => n.id === dstId)!;
              const active =
                selectedNodeId === srcId || selectedNodeId === dstId;
              const dx = dst.x - src.x;
              const dy = dst.y - src.y;
              const dist = Math.hypot(dx, dy) || 1;
              const x1 = src.x + (dx / dist) * 62;
              const y1 = src.y + (dy / dist) * 22;
              const x2 = dst.x - (dx / dist) * 66;
              const y2 = dst.y - (dy / dist) * 22;
              return (
                <line
                  key={`${srcId}-${dstId}`}
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  stroke={active ? "#0f172a" : "#cbd5e1"}
                  strokeWidth={active ? 2.2 : 1.2}
                  markerEnd={
                    active ? "url(#ct-arrow-active)" : "url(#ct-arrow)"
                  }
                />
              );
            })}

            {NODES.map((node) => {
              const isSelected = node.id === selectedNodeId;
              const isOutcome = node.id === "failure";
              return (
                <g
                  key={node.id}
                  transform={`translate(${node.x}, ${node.y})`}
                  onClick={() => setSelectedNodeId(node.id)}
                  className="cursor-pointer"
                >
                  <rect
                    x={-64}
                    y={-21}
                    width={128}
                    height={42}
                    rx={10}
                    fill={
                      isSelected
                        ? "#0f172a"
                        : isOutcome
                          ? "#fef2f2"
                          : "#ffffff"
                    }
                    stroke={
                      isSelected
                        ? "#0f172a"
                        : isOutcome
                          ? "#ef4444"
                          : "#94a3b8"
                    }
                    strokeWidth={isSelected ? 2 : 1.2}
                  />
                  <text
                    textAnchor="middle"
                    dominantBaseline="central"
                    fontSize={12}
                    fontWeight={600}
                    fill={
                      isSelected
                        ? "#ffffff"
                        : isOutcome
                          ? "#991b1b"
                          : "#0f172a"
                    }
                  >
                    {node.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-serif font-bold text-slate-900">
              {selectedNode.label}
            </span>
            <span className="rounded bg-white border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-600">
              {selectedNode.tier}
            </span>
          </div>
          <p className="font-mono text-xs text-slate-800 bg-white border border-slate-200 rounded px-2.5 py-1.5 overflow-x-auto">
            {selectedNode.equation}
          </p>
          <p className="text-xs text-slate-600">{selectedNode.description}</p>
        </div>
      </div>
      </Tilt3D>

      {/* Interactive do-Operator Preview */}
      <Tilt3D maxTilt={3.5} scale={1.006} className="lg:col-span-5">
      <div className="h-full rounded-2xl border border-slate-200 bg-white p-6 shadow-sm flex flex-col justify-between gap-4">
        <div className="space-y-1">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Interactive do-Operator Sandbox
          </p>
          <h3 className="font-serif text-xl font-bold text-slate-900">
            Simulate do(lubrication_level = {doLubrication.toFixed(2)})
          </h3>
          <p className="text-xs text-slate-600">
            Mirrors CausalTwin&apos;s exact authoritative equations in{" "}
            <code>backend/causal/intervention.py</code> (deterministic mean
            structural response, synthetic reference SCM).
          </p>
        </div>

        <div className="space-y-3">
          <label className="block space-y-1">
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Machine Age (years)</span>
              <span className="font-mono">{machineAge} yr</span>
            </div>
            <input
              type="range"
              min={0}
              max={20}
              step={1}
              value={machineAge}
              onChange={(e) => setMachineAge(Number(e.target.value))}
              className="w-full accent-slate-900"
            />
          </label>

          <label className="block space-y-1">
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Operating Pressure (bar)</span>
              <span className="font-mono">{operatingPressure.toFixed(1)} bar</span>
            </div>
            <input
              type="range"
              min={1}
              max={12}
              step={0.2}
              value={operatingPressure}
              onChange={(e) => setOperatingPressure(Number(e.target.value))}
              className="w-full accent-slate-900"
            />
          </label>

          <label className="block space-y-1">
            <div className="flex justify-between text-xs font-medium text-slate-700">
              <span>Maintenance Quality (score)</span>
              <span className="font-mono">{maintenanceQuality.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min={0}
              max={1}
              step={0.05}
              value={maintenanceQuality}
              onChange={(e) => setMaintenanceQuality(Number(e.target.value))}
              className="w-full accent-slate-900"
            />
          </label>

          <label className="block space-y-1 rounded-xl border border-slate-200 bg-slate-50 p-3">
            <div className="flex justify-between text-xs font-semibold text-slate-900">
              <span>Intervention: do(lubrication_level)</span>
              <span className="font-mono">{doLubrication.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min={0.05}
              max={1.0}
              step={0.01}
              value={doLubrication}
              onChange={(e) => setDoLubrication(Number(e.target.value))}
              className="w-full accent-slate-900"
            />
            <p className="text-[11px] text-slate-500">
              Graph surgery severs incoming edges into{" "}
              <code>lubrication_level</code> and propagates downstream to{" "}
              <code>vibration</code>, <code>temperature</code>, and{" "}
              <code>failure</code>.
            </p>
          </label>
        </div>

        <div className="grid grid-cols-3 gap-2.5 text-center">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
            <p className="text-[11px] text-slate-500">Baseline Risk</p>
            <p className="font-mono text-lg font-bold text-slate-900">
              {(baseline.prob * 100).toFixed(1)}%
            </p>
            <p className="text-[10px] text-slate-500">
              Lub={baseline.lub.toFixed(2)}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
            <p className="text-[11px] text-slate-500">Post-do() Risk</p>
            <p className="font-mono text-lg font-bold text-slate-900">
              {(intervened.prob * 100).toFixed(1)}%
            </p>
            <p className="text-[10px] text-slate-500">
              Temp={intervened.temp.toFixed(1)}°C
            </p>
          </div>
          <div className="rounded-xl border border-slate-900 bg-slate-900 p-3 text-white">
            <p className="text-[11px] text-slate-300">Causal Shift</p>
            <p className="font-mono text-lg font-bold">
              {riskDelta >= 0 ? "+" : ""}
              {(riskDelta * 100).toFixed(1)}pp
            </p>
            <p className="text-[10px] text-slate-300">
              Vib={intervened.vib.toFixed(2)}
            </p>
          </div>
        </div>

        <Link
          href="/studio/interventions"
          className={cn(buttonVariants({ size: "sm" }), "w-full justify-center")}
        >
          <FlaskConical className="mr-1.5 h-4 w-4" />
          Run Full Monte Carlo + Bootstrap CIs in Studio
          <ArrowRight className="ml-1.5 h-4 w-4" />
        </Link>
      </div>
      </Tilt3D>
    </div>
  );
}
