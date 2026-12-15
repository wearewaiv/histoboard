"use client";

/**
 * Sepia HER2 Robustness Table
 *
 * Renders the HER2 cross-scanner robustness board of Sepia: four equally
 * weighted metrics measured on TUM-HER2-TwoScans, a paired dataset created by
 * the Schüffler Lab at the Technical University of Munich: 200 breast cancer
 * HER2 slides scanned on a Leica Aperio GT450 and rescanned on an Aperio AT2.
 *
 *   - TUM-HER2 GT450 / AT2: QWK of predicted HER2 grades against the reference
 *     grade on each scanner (the same columns as on the main Sepia board)
 *   - Cross-scanner agreement: QWK between the predictions on the two scans
 *   - Own-slide retrieval: Recall@1 of the same tile across scanners
 *
 * All four are higher is better. Models keep the order of the official board:
 * mean of the four ranks, ties broken by the mean of the four raw values.
 *
 * Used by: app/benchmarks/[id]/page.tsx (benchmark ID "sepia_her2_robustness")
 */

import React, { useMemo } from "react";
import Link from "next/link";
import type { Model, Task, Result } from "@/types";
import type { TaskValueStats } from "@/lib/utils";
import { cn, formatMetricLabel, formatNumber, getValueColor } from "@/lib/utils";
import { TD_MODEL_CLASSES, TD_AVG_CLASSES } from "@/lib/tableUtils";

const AGGREGATE_TASK_ID = "sepia_her2_robustness_aggregate";
const LEADERBOARD_URL = "https://wearewaiv.github.io/sepia/leaderboard/";
const DATASET_URL =
  "https://huggingface.co/datasets/SchuefflerLab/tum-her2-twoscans";

/** Aggregate row: `value` is the mean rank, `displayRank` the board position. */
interface SepiaRobustnessResult extends Result {
  displayRank?: number;
}

interface SepiaHer2RobustnessTableProps {
  models: Model[];
  tasks: Task[];
  results: Result[];
  modelRankings: { modelId: string; overallRank: number }[];
}

export function SepiaHer2RobustnessTable({
  models,
  tasks,
  results,
}: SepiaHer2RobustnessTableProps) {
  const robustnessResults = results as SepiaRobustnessResult[];

  // Official mean rank and board position per model.
  const aggregate = useMemo(() => {
    const map = new Map<string, { meanRank: number; position: number }>();
    for (const r of robustnessResults) {
      if (r.taskId === AGGREGATE_TASK_ID) {
        map.set(r.modelId, {
          meanRank: r.value,
          position: r.displayRank ?? Infinity,
        });
      }
    }
    return map;
  }, [robustnessResults]);

  // modelId -> taskId -> result
  const resultsMap = useMemo(() => {
    const map = new Map<string, Map<string, Result>>();
    for (const r of robustnessResults) {
      if (r.taskId === AGGREGATE_TASK_ID) continue;
      if (!map.has(r.modelId)) map.set(r.modelId, new Map());
      map.get(r.modelId)!.set(r.taskId, r);
    }
    return map;
  }, [robustnessResults]);

  // Consecutive metrics of the same kind share one header cell.
  const groupSpans = useMemo(() => {
    const spans: { group: string; count: number }[] = [];
    for (const task of tasks) {
      const group = String(task.category);
      const last = spans[spans.length - 1];
      if (last && last.group === group) last.count += 1;
      else spans.push({ group, count: 1 });
    }
    return spans;
  }, [tasks]);

  const columnStats = useMemo(() => {
    const stats = new Map<string, TaskValueStats>();
    for (const task of tasks) {
      const values = [...resultsMap.values()]
        .map((byTask) => byTask.get(task.id)?.value)
        .filter((v): v is number => v !== undefined);
      if (values.length) {
        stats.set(task.id, { min: Math.min(...values), max: Math.max(...values) });
      }
    }
    return stats;
  }, [tasks, resultsMap]);

  const sortedModels = useMemo(
    () =>
      models
        .filter((m) => aggregate.has(m.id))
        .sort((a, b) => {
          const x = aggregate.get(a.id)!;
          const y = aggregate.get(b.id)!;
          return x.position - y.position || x.meanRank - y.meanRank;
        }),
    [models, aggregate]
  );

  return (
    <div>
      <div className="mb-4 space-y-2 text-sm text-muted-foreground">
        <p>
          The data is{" "}
          <a
            href={DATASET_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-primary hover:underline"
          >
            TUM-HER2-TwoScans
          </a>
          , a paired dataset created by the{" "}
          <span className="font-medium text-foreground">
            Schüffler Lab at the Technical University of Munich (TUM)
          </span>
          : 200 breast cancer HER2 slides scanned on a Leica Aperio GT450 and
          rescanned on an Aperio AT2. Each model is ranked on four equally
          weighted metrics, all higher is better. Models are ordered by the
          official mean of the four ranks (lower is better); a tie is broken
          by the mean of the four values.
        </p>
        <ul className="list-disc space-y-1 pl-5">
          <li>
            <span className="font-medium text-foreground">
              TUM-HER2 GT450 and AT2
            </span>
            : quadratic-weighted kappa (QWK) between the HER2 grades predicted
            by heads trained on ADEL and the reference grades, on each scanner.
            These are the same two columns as on the{" "}
            <Link href="/benchmarks/sepia" className="text-primary hover:underline">
              main Sepia board
            </Link>
            , which the official ranking also counts in both.
          </li>
          <li>
            <span className="font-medium text-foreground">
              Cross-scanner agreement
            </span>
            : QWK between a model&apos;s predictions on the GT450 and the AT2
            scan of the same tiles, without the labels.
          </li>
          <li>
            <span className="font-medium text-foreground">
              Own-slide retrieval
            </span>
            : Recall@1 when each tile is searched among all tiles of its slide
            under both scanners; the match is the same tile under the other
            scanner.
          </li>
        </ul>
        <p>
          QWK intervals are 95% bootstrap intervals that resample cases;
          retrieval has no interval. The rank of each value is shown beneath
          it. See the{" "}
          <a
            href={LEADERBOARD_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="text-primary hover:underline"
          >
            official leaderboard
          </a>{" "}
          (Robustness tab).
        </p>
      </div>

      <div className="overflow-x-auto overflow-y-auto max-h-[70vh] border rounded-lg">
        <table className="w-full border-collapse text-sm">
          <thead className="sticky top-0 z-20">
            <tr className="bg-muted">
              <th className="sticky left-0 z-30 bg-muted" />
              <th className="bg-muted" />
              {groupSpans.map((span, index) => (
                <th
                  key={`${span.group}-${index}`}
                  colSpan={span.count}
                  className="border-l border-b px-2 py-1 text-center text-[11px] font-medium uppercase tracking-wide text-muted-foreground bg-muted whitespace-nowrap"
                >
                  {span.group}
                </th>
              ))}
            </tr>
            <tr className="border-b bg-muted">
              <th className="sticky left-0 z-30 bg-muted px-3 py-2 text-left font-semibold min-w-[170px]">
                Model
              </th>
              <th className="px-2 py-2 text-center font-semibold min-w-[80px] bg-muted">
                <div className="text-xs leading-tight">
                  Mean rank
                  <div className="text-[10px] text-muted-foreground font-normal mt-0.5">
                    {tasks.length} metrics
                  </div>
                </div>
              </th>
              {tasks.map((task) => (
                <th
                  key={task.id}
                  className="px-2 py-2 text-center font-semibold min-w-[130px] bg-muted align-top"
                >
                  <div className="text-xs whitespace-normal leading-tight">
                    {task.name}
                  </div>
                  <div className="text-[10px] text-muted-foreground font-normal mt-0.5">
                    {formatMetricLabel(task.metric)}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sortedModels.map((model, sortIdx) => {
              const modelResults = resultsMap.get(model.id);
              const meanRank = aggregate.get(model.id)?.meanRank;
              return (
                <tr
                  key={model.id}
                  className="border-b hover:bg-muted/30 transition-colors"
                >
                  <td className={TD_MODEL_CLASSES}>
                    <div className="flex items-center gap-2">
                      <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-muted text-xs font-medium">
                        {sortIdx + 1}
                      </span>
                      <Link
                        href={`/models/${model.id}`}
                        className="font-medium text-primary hover:underline whitespace-nowrap"
                      >
                        {model.name}
                      </Link>
                    </div>
                  </td>
                  <td className={TD_AVG_CLASSES}>
                    {meanRank !== undefined ? formatNumber(meanRank, 2) : "-"}
                  </td>
                  {tasks.map((task) => {
                    const result = modelResults?.get(task.id);
                    if (!result) {
                      return (
                        <td
                          key={task.id}
                          className="px-2 py-2 text-center text-muted-foreground"
                        >
                          -
                        </td>
                      );
                    }
                    const hasInterval =
                      result.ciLower !== undefined && result.ciUpper !== undefined;
                    return (
                      <td
                        key={task.id}
                        className={cn(
                          "px-2 py-2 text-center tabular-nums",
                          getValueColor(result.value, columnStats.get(task.id))
                        )}
                      >
                        <div className="flex flex-col items-center leading-tight">
                          <span className="font-medium">
                            {formatNumber(result.value, 4)}
                          </span>
                          {hasInterval && (
                            <span className="text-[9px] text-muted-foreground opacity-80 whitespace-nowrap">
                              [{formatNumber(result.ciLower!, 4)}–
                              {formatNumber(result.ciUpper!, 4)}]
                            </span>
                          )}
                          <span className="text-[9px] text-muted-foreground opacity-80">
                            rank{" "}
                            {formatNumber(
                              result.rank,
                              Number.isInteger(result.rank) ? 0 : 1
                            )}
                          </span>
                        </div>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
