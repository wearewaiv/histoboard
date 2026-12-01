"use client";

/**
 * Scaling Laws bubble chart: Robustness vs Performance.
 *
 * X-axis: average normalized robustness across selected robustness benchmarks.
 * Y-axis: average normalized performance across selected performance benchmarks.
 * Bubble size encodes model parameter count.
 *
 * @module components/charts/ScalingLawsChart
 */

import { useMemo, useState, useCallback, useEffect } from "react";
import {
  buildScalingLawsData,
  ALL_PERFORMANCE_BENCHMARKS,
  DEFAULT_SELECTED_BENCHMARKS,
  ALL_ROBUSTNESS_BENCHMARKS,
  DEFAULT_SELECTED_ROBUSTNESS,
} from "@/lib/scalingLaws";
import { useSetToggle } from "@/hooks";
import { MultiSelectDropdown } from "@/components/ui/multi-select-dropdown";
import { ScalingScatterPlot } from "./ScalingScatterPlot";
import type { Model, Task, Result } from "@/types";

interface ScalingLawsChartProps {
  models: Model[];
  tasks: Task[];
  results: Result[];
}

export function ScalingLawsChart({
  models,
  tasks,
  results,
}: ScalingLawsChartProps) {
  // -- State --
  const perf = useSetToggle(
    ALL_PERFORMANCE_BENCHMARKS.map((b) => b.id),
    { initialSelection: Array.from(DEFAULT_SELECTED_BENCHMARKS) },
  );
  const robust = useSetToggle(
    ALL_ROBUSTNESS_BENCHMARKS.map((b) => b.id),
    { initialSelection: Array.from(DEFAULT_SELECTED_ROBUSTNESS) },
  );
  const [excludedModelIds, setExcludedModelIds] = useState<Set<string>>(new Set());

  // -- Data --
  const allDataPoints = useMemo(
    () => buildScalingLawsData(models, tasks, results, perf.selected, robust.selected),
    [models, tasks, results, perf.selected, robust.selected],
  );
  // Reset exclusions whenever the set of available models changes (e.g. benchmark switch)
  const availableModelKey = useMemo(
    () => allDataPoints.map((d) => d.modelId).sort().join(","),
    [allDataPoints],
  );
  useEffect(() => { setExcludedModelIds(new Set()); }, [availableModelKey]);

  const availableModelOptions = useMemo(
    () => allDataPoints.map((d) => ({ id: d.modelId, label: d.modelName })),
    [allDataPoints],
  );
  const selectedModelIds = useMemo(
    () => new Set(allDataPoints.map((d) => d.modelId).filter((id) => !excludedModelIds.has(id))),
    [allDataPoints, excludedModelIds],
  );
  const toggleModel = useCallback((id: string) => {
    setExcludedModelIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }, []);
  const selectAllModels = useCallback(() => setExcludedModelIds(new Set()), []);
  const clearAllModels = useCallback(
    () => setExcludedModelIds(new Set(allDataPoints.map((d) => d.modelId))),
    [allDataPoints],
  );

  const dataPoints = useMemo(
    () => allDataPoints.filter((d) => !excludedModelIds.has(d.modelId)),
    [allDataPoints, excludedModelIds],
  );

  // -- Render --
  const hasValidSelections = perf.selected.size > 0 && robust.selected.size > 0;

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Robustness:</span>
          <MultiSelectDropdown
            label="Robustness"
            options={ALL_ROBUSTNESS_BENCHMARKS}
            selectedIds={robust.selected}
            onToggle={robust.toggle}
            onSelectAll={robust.selectAll}
            onClearAll={robust.clearAll}
            size="sm"
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Performance:</span>
          <MultiSelectDropdown
            label="Performance"
            options={ALL_PERFORMANCE_BENCHMARKS}
            selectedIds={perf.selected}
            onToggle={perf.toggle}
            onSelectAll={perf.selectAll}
            onClearAll={perf.clearAll}
            size="sm"
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-foreground">Models:</span>
          <MultiSelectDropdown
            label="Models"
            options={availableModelOptions}
            selectedIds={selectedModelIds}
            onToggle={toggleModel}
            onSelectAll={selectAllModels}
            onClearAll={clearAllModels}
            size="sm"
          />
        </div>
      </div>

      {!hasValidSelections ? (
        <div className="flex h-[500px] items-center justify-center text-muted-foreground">
          Please select at least one robustness and one performance benchmark.
        </div>
      ) : dataPoints.length === 0 ? (
        <div className="flex h-[500px] items-center justify-center text-muted-foreground">
          No models with data for all selected benchmarks.
        </div>
      ) : (
        <ScalingScatterPlot points={dataPoints.map(p => ({ ...p, x: p.robustness }))} />
      )}
    </div>
  );
}
