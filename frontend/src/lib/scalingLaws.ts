/** Comparable, equally weighted benchmark scores for exploratory scatter plots. */
import type { Result, Task, Model } from "@/types";
interface BenchmarkOption { id: string; label: string }
export interface SizePerformanceDataPoint {
  modelId: string; modelName: string; organization: string;
  params: number; performance: number; benchmarkCount: number;
}
export interface ScalingLawsDataPoint extends SizePerformanceDataPoint { robustness: number }

export const ALL_ROBUSTNESS_BENCHMARKS: BenchmarkOption[] = [
  { id: "pathorob", label: "PathoROB" },
  { id: "plism", label: "Plismbench" },
  { id: "croma", label: "CRoMa" },
  { id: "sepia_her2_robustness", label: "Sepia HER2 (IHC)" },
];

/**
 * Default selection for robustness benchmarks.
 */
export const DEFAULT_SELECTED_ROBUSTNESS = new Set(["pathorob", "plism"]);

/**
 * Available performance benchmarks (excluding robustness-focused ones).
 * Patho-Bench is withheld until official repository results are available.
 */
export const ALL_PERFORMANCE_BENCHMARKS: BenchmarkOption[] = [
  { id: "eva", label: "EVA" },
  { id: "pathbench", label: "HKUST PathBench" },
  { id: "stanford", label: "Stanford PathBench" },
  { id: "hest", label: "HEST" },
  { id: "pfm_densebench", label: "PFM-DenseBench" },
  { id: "sepia", label: "Sepia (IHC)" },
  { id: "sinai", label: "Sinai SSL" },
  { id: "stamp", label: "STAMP" },
  { id: "thunder", label: "THUNDER" },
  { id: "bc_survival_gustafsson", label: "BC Survival" },
];

/**
 * All benchmarks combined (performance + robustness) for the size vs performance chart.
 */
export const ALL_BENCHMARKS: BenchmarkOption[] = [
  // Performance benchmarks
  { id: "eva", label: "EVA" },
  { id: "pathbench", label: "HKUST PathBench" },
  { id: "stanford", label: "Stanford PathBench" },
  { id: "hest", label: "HEST" },
  { id: "sinai", label: "Sinai SSL" },
  { id: "stamp", label: "STAMP" },
  { id: "thunder", label: "THUNDER" },
  { id: "bc_survival_gustafsson", label: "BC Survival" },
  // Segmentation benchmarks
  { id: "pfm_densebench", label: "PFM-DenseBench" },
  // Immunohistochemistry benchmarks
  { id: "sepia", label: "Sepia (IHC)" },
  // Robustness benchmarks
  { id: "pathorob", label: "PathoROB" },
  { id: "plism", label: "Plismbench" },
  { id: "croma", label: "CRoMa" },
  { id: "sepia_her2_robustness", label: "Sepia HER2 (IHC)" },
];

/**
 * Default selection for the model size vs performance chart.
 */
export const DEFAULT_SIZE_PERF_BENCHMARKS = new Set(["thunder", "pfm_densebench", "pathbench"]);

/**
 * Default selection for performance benchmarks.
 */
export const DEFAULT_SELECTED_BENCHMARKS = new Set(["thunder", "pfm_densebench", "pathbench"]);


export function parseModelParams(params: string): number {
  const match = params?.trim().match(/^(\d+(?:\.\d+)?)\s*([MB])$/i);
  return match ? Number(match[1]) * (match[2].toUpperCase() === "B" ? 1000 : 1) : NaN;
}
const mean = (values: number[]) => values.reduce((a, b) => a + b, 0) / values.length;
const aggregates: Record<string, string> = {
  thunder: "thunder_ranksum", pfm_densebench: "pfm_densebench_avgrank", croma: "croma_aggregate",
  sepia: "sepia_aggregate", sepia_her2_robustness: "sepia_her2_robustness_aggregate",
};

/** Use official lower-is-better aggregates where supplied. Otherwise require
 * every registered task and average task scores. Normalize each benchmark over
 * its complete-coverage field before combining, so task-rich panels do not
 * outweigh smaller panels. Excluding a point never changes normalization.
 */
export function normalizedBenchmarkScores(benchmarkId: string, tasks: Task[], results: Result[]): Map<string, number> {
  const aggregate = aggregates[benchmarkId];
  const taskIds = aggregate ? [aggregate] : tasks.filter(t => t.benchmarkId === benchmarkId).map(t => t.id);
  if (!taskIds.length) return new Map();
  const wanted = new Set(taskIds);
  const byModel = new Map<string, Map<string, number>>();
  for (const result of results) {
    if (!wanted.has(result.taskId) || !Number.isFinite(result.value)) continue;
    if (!byModel.has(result.modelId)) byModel.set(result.modelId, new Map());
    byModel.get(result.modelId)!.set(result.taskId, result.value);
  }
  const raw = [...byModel.entries()].filter(([, values]) => values.size === wanted.size)
    .map(([id, values]) => [id, mean([...values.values()])] as const);
  if (!raw.length) return new Map();
  const min = Math.min(...raw.map(([, v]) => v));
  const max = Math.max(...raw.map(([, v]) => v));
  return new Map(raw.map(([id, v]) => [id, max === min ? 0.5 : aggregate ? (max - v) / (max - min) : (v - min) / (max - min)]));
}
function scoresForSelection(tasks: Task[], results: Result[], selected: Set<string>) {
  return [...selected].map(id => normalizedBenchmarkScores(id, tasks, results));
}
function completeMean(id: string, scores: Map<string, number>[]): number | null {
  if (!scores.length || scores.some(score => !score.has(id))) return null;
  return mean(scores.map(score => score.get(id)!));
}
export function buildSizePerformanceData(models: Model[], tasks: Task[], results: Result[], selected: Set<string>): SizePerformanceDataPoint[] {
  const scores = scoresForSelection(tasks, results, selected);
  return models.flatMap(model => {
    const params = parseModelParams(model.params);
    const performance = completeMean(model.id, scores);
    return performance === null || !Number.isFinite(params) || params <= 0 ? [] : [{
      modelId: model.id, modelName: model.name, organization: model.organization,
      params, performance, benchmarkCount: selected.size,
    }];
  });
}
export function buildScalingLawsData(models: Model[], tasks: Task[], results: Result[], performance: Set<string>, robustness: Set<string>): ScalingLawsDataPoint[] {
  const scores = scoresForSelection(tasks, results, robustness);
  return buildSizePerformanceData(models, tasks, results, performance).flatMap(point => {
    const robustness = completeMean(point.modelId, scores);
    return robustness === null ? [] : [{ ...point, robustness }];
  });
}
