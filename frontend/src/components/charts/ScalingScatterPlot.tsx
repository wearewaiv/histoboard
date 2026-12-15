"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { placeScatterLabels } from "@/lib/scatterLabels";
import { computeLinearRegression } from "@/lib/regression";
import type { SizePerformanceDataPoint } from "@/lib/scalingLaws";

type Point = SizePerformanceDataPoint & { x: number };
const sizeLabel = (n: number) => n >= 1000 ? `${(n / 1000).toFixed(2)}B` : `${Math.round(n)}M`;

/** Connected name callouts occupy distinct rows beside the data area. The model
 * list also keeps coincident points individually accessible. */
export function ScalingScatterPlot({ points, sizeAxis = false }: { points: Point[]; sizeAxis?: boolean }) {
  const frame = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(700);
  useEffect(() => {
    const element = frame.current;
    if (!element) return;
    const observer = new ResizeObserver(entries => setWidth(Math.max(260, Math.floor(entries[0].contentRect.width))));
    observer.observe(element);
    return () => observer.disconnect();
  }, [points.length > 0]);
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [logScale, setLogScale] = useState(false);
  const [trend, setTrend] = useState(true);
  const [showNames, setShowNames] = useState(true);
  const clipId = useId().replace(/:/g, "");
  const selected = points.find(p => p.modelId === selectedId);
  const list = useMemo(() => [...points].sort((a, b) => b.performance - a.performance || a.modelName.localeCompare(b.modelName)), [points]);
  const matches = list.filter(p => `${p.modelName} ${p.organization}`.toLowerCase().includes(query.toLowerCase()));
  const tx = (n: number) => sizeAxis && logScale ? Math.log10(n) : n;
  const xs = points.map(p => tx(p.x));
  const low = sizeAxis ? Math.min(...xs) : 0;
  const high = sizeAxis ? Math.max(...xs) : 1;
  const pad = sizeAxis ? Math.max((high - low) * 0.1, logScale ? 0.1 : 5) : 0.04;
  const domain = [low - pad, high + pad];
  const chartWidth = showNames ? Math.max(width, 680) : width;
  const height = showNames ? Math.max(440, points.length * 20 + 100) : 440;
  const bottom = height - 66;
  const nameColumnWidth = Math.max(180, ...points.map(p => p.modelName.length * 7 + 24));
  const plotRight = chartWidth - (showNames ? nameColumnWidth + 24 : 24);
  const labelX = plotRight + 24;
  const x = (n: number) => 56 + (n - domain[0]) / (domain[1] - domain[0]) * (plotRight - 56);
  const y = (n: number) => bottom - n * (bottom - 42);
  const labels = showNames ? placeScatterLabels(points.map(p => ({ ...p, targetY: y(p.performance) })), 42, bottom) : [];
  const regression = trend ? computeLinearRegression(points.map(p => ({ x: tx(p.x), y: p.performance }))) : null;
  const tickCount = plotRight - 56 < 420 ? 3 : 5;
  const ticks = Array.from({ length: tickCount }, (_, i) => low + (high - low) * i / (tickCount - 1)).filter((n, i, a) => i === 0 || n !== a[i - 1]);
  const csv = () => {
    const quote = (v: string | number) => `"${String(v).replaceAll('"', '""')}"`;
    const rows = [["model", "parameters_millions", sizeAxis ? "size_millions" : "normalized_robustness", "normalized_performance"], ...list.map(p => [p.modelName, p.params, p.x, p.performance])];
    const url = URL.createObjectURL(new Blob([rows.map(r => r.map(quote).join(",")).join("\n")], { type: "text/csv" }));
    const a = document.createElement("a"); a.href = url; a.download = sizeAxis ? "size-performance.csv" : "robustness-performance.csv"; a.click(); URL.revokeObjectURL(url);
  };
  if (!points.length) return <div className="rounded-xl bg-muted p-12 text-center text-muted-foreground">No models have complete data for this selection. Try fewer benchmarks.</div>;

  return <div className="space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4 text-sm">
      <p className="font-medium">{points.length} comparable models <span className="font-normal text-muted-foreground">· select a dot or a name</span></p>
      <div className="flex flex-wrap items-center gap-4">
        {sizeAxis && <label className="flex items-center gap-2"><input type="checkbox" checked={logScale} onChange={e => setLogScale(e.target.checked)} /> Log size</label>}
        <label className="flex items-center gap-2"><input type="checkbox" checked={showNames} onChange={e => setShowNames(e.target.checked)} /> Model names</label>
        <label className="flex items-center gap-2"><input type="checkbox" checked={trend} onChange={e => setTrend(e.target.checked)} /> Linear fit</label>
        <button type="button" className="text-primary underline underline-offset-4" onClick={csv}>Export CSV</button>
      </div>
    </div>
    <div className="grid min-w-0 gap-5 xl:grid-cols-[minmax(0,1fr)_280px]">
      <div className="min-w-0">
        <div ref={frame} className="overflow-x-auto rounded-xl border bg-hematoxylin-50/40">
          <svg viewBox={`0 0 ${chartWidth} ${height}`} style={{ width: chartWidth, maxWidth: "none" }} className="block" role="group" aria-label={sizeAxis ? "Model size versus normalized performance" : "Robustness versus normalized performance"}>
            <defs><clipPath id={clipId}><rect x="40" y="22" width={plotRight - 24} height={bottom - 6} /></clipPath></defs>
            {[0, .25, .5, .75, 1].map(t => <g key={t}>
              <line x1="56" x2={plotRight} y1={y(t)} y2={y(t)} stroke="#dedfec" strokeDasharray={t === 0 ? undefined : "3 5"} />
              <text x="44" y={y(t) + 4} textAnchor="end" fontSize="12" fill="#62647f">{t.toFixed(2)}</text>
            </g>)}
            {ticks.map(t => <g key={t}>
              <line x1={x(t)} x2={x(t)} y1={bottom} y2={bottom + 6} stroke="#9193ae" />
              <text x={x(t)} y={bottom + 26} textAnchor="middle" fontSize="12" fill="#62647f">{sizeAxis ? sizeLabel(logScale ? 10 ** t : t) : t.toFixed(2)}</text>
            </g>)}
            <text transform={`translate(18 ${(bottom + 42) / 2}) rotate(-90)`} textAnchor="middle" fontSize="12" fill="#414365">Normalized performance ↑</text>
            <text x={(plotRight + 56) / 2} y={height - 12} textAnchor="middle" fontSize="12" fill="#414365">{sizeAxis ? `Model parameters${logScale ? " · logarithmic scale" : ""}` : "Normalized robustness →"}</text>
            <g clipPath={`url(#${clipId})`}>
              {regression && <line data-testid="linear-fit" x1={x(domain[0])} x2={x(domain[1])} y1={y(regression.intercept + regression.slope * domain[0])} y2={y(regression.intercept + regression.slope * domain[1])} stroke="#ff5a60" strokeWidth="2" strokeDasharray="6 5" />}
              {[...points].sort((a, b) => b.params - a.params).map(p => <circle key={p.modelId} cx={x(tx(p.x))} cy={y(p.performance)} r={sizeAxis ? 6 : 4 + Math.sqrt(p.params / Math.max(...points.map(p => p.params))) * 12}
                fill={p.modelId === selectedId ? "#ff5a60" : "#7678b9"} fillOpacity={p.modelId === selectedId ? 1 : query && !matches.includes(p) ? .12 : .65}
                stroke="white" strokeWidth="1.5" role="button" tabIndex={0} aria-pressed={p.modelId === selectedId}
                aria-label={`${p.modelName}, ${sizeLabel(p.params)}, performance ${p.performance.toFixed(3)}`}
                className="cursor-pointer focus:stroke-[#222222] focus:stroke-[3] outline-none"
                onClick={() => setSelectedId(p.modelId)} onFocus={() => setSelectedId(p.modelId)}
                onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setSelectedId(p.modelId); } }}>
                <title>{`${p.modelName} · ${sizeLabel(p.params)} · ${p.performance.toFixed(3)}`}</title>
              </circle>)}
              {selected && <circle cx={x(tx(selected.x))} cy={y(selected.performance)} r={sizeAxis ? 10 : 9 + Math.sqrt(selected.params / Math.max(...points.map(p => p.params))) * 12} fill="none" stroke="#ff5a60" strokeWidth="2" pointerEvents="none" />}
            </g>
            {showNames && <g aria-label="Model name callouts">
              {labels.map(p => <g key={p.modelId}>
                <path d={`M ${x(tx(p.x))} ${p.targetY} L ${plotRight + 8} ${p.targetY} L ${labelX - 6} ${p.labelY}`} fill="none" stroke={selectedId === p.modelId ? "#ff5a60" : "#7678b9"} strokeOpacity={selectedId === p.modelId ? .9 : .3} strokeWidth="1" pointerEvents="none" />
                <text x={labelX} y={p.labelY} dominantBaseline="middle" fontSize="12" fontWeight={selectedId === p.modelId ? 600 : 400} fill={selectedId === p.modelId ? "#b92f44" : "#414365"}
                  className="cursor-pointer" role="button" tabIndex={0} aria-pressed={selectedId === p.modelId} aria-label={`Select ${p.modelName}`}
                  onClick={() => setSelectedId(p.modelId)} onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setSelectedId(p.modelId); } }}>
                  {p.modelName}
                </text>
              </g>)}
            </g>}
          </svg>
        </div>
        {showNames && width < chartWidth && <p className="mt-2 text-xs text-muted-foreground">Swipe horizontally to see the model names, or turn off “Model names” for a compact view.</p>}
        <div className="mt-3 min-h-24 rounded-xl border border-hematoxylin-200 bg-white p-4" aria-live="polite">
          {selected ? <>
            <Link href={`/models/${selected.modelId}`} className="font-semibold text-primary hover:underline">{selected.modelName} ↗</Link>
            <p className="mt-1 text-xs text-muted-foreground">{selected.organization}</p>
            <p className="mt-2 text-sm tabular-nums">{sizeLabel(selected.params)} parameters · Performance {selected.performance.toFixed(3)}{!sizeAxis && ` · Robustness ${selected.x.toFixed(3)}`}</p>
          </> : <p className="text-sm text-muted-foreground">Select a point, its connected name, or a model in the list to inspect its values and open its profile.</p>}
        </div>
        {regression && <p className="mt-3 text-xs text-muted-foreground">Linear fit against {sizeAxis ? logScale ? "log₁₀(parameters)" : "parameters" : "normalized robustness"}: R² = {regression.r2.toFixed(3)}. This is an observational association, not a causal relationship.</p>}
        {trend && !regression && <p className="mt-3 text-xs text-muted-foreground">A linear fit requires at least two models with different x values.</p>}
        {!sizeAxis && <p className="mt-3 text-xs text-muted-foreground">Larger bubbles indicate more parameters; coral marks the selected model.</p>}
      </div>
      <div className="min-w-0 rounded-xl border bg-card p-3">
        <label className="mb-2 block text-xs font-semibold uppercase tracking-wider text-muted-foreground" htmlFor={`${clipId}-search`}>Find a model</label>
        <input id={`${clipId}-search`} value={query} onChange={e => setQuery(e.target.value)} placeholder="Name or organization…" className="mb-3 w-full rounded-lg border bg-background px-3 py-2 text-sm" />
        <div className="max-h-[390px] overflow-y-auto space-y-1" role="group" aria-label="Models, sorted by performance">
          {matches.map(p => <button type="button" key={p.modelId} aria-pressed={selectedId === p.modelId} onClick={() => setSelectedId(p.modelId)} className={`flex w-full items-start justify-between gap-3 rounded-lg px-3 py-2.5 text-left text-sm ${selectedId === p.modelId ? "bg-hematoxylin-100 text-hematoxylin-800" : "hover:bg-muted"}`}>
            <span className="min-w-0 break-words">{p.modelName}<span className="mt-0.5 block text-xs text-muted-foreground">{sizeLabel(p.params)}</span></span>
            <span className="tabular-nums text-muted-foreground">{p.performance.toFixed(3)}</span>
          </button>)}
          {!matches.length && <p className="p-3 text-sm text-muted-foreground">No matching model.</p>}
        </div>
      </div>
    </div>
    <details className="rounded-lg bg-muted/60 p-4 text-xs leading-relaxed text-muted-foreground">
      <summary className="cursor-pointer font-medium">How these scores are calculated</summary>
      <p className="mt-2">Only models with every registered task in every selected benchmark, or its official aggregate, and a known parameter count are shown. THUNDER uses its official rank sum; PFM-DenseBench, CRoMa and both Sepia boards use their official rank aggregates (lower is better). Other benchmarks use the mean of their task scores. Each benchmark is min–max normalized over its complete-coverage field, oriented so higher is better, then weighted equally. A constant benchmark maps to 0.5. Filtering displayed models does not change this reference field. Only results from official benchmark sources enter these plots. Scores are relative to the available field, not measures of clinical utility.</p>
    </details>
  </div>;
}
