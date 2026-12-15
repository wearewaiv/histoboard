"use client";

/**
 * Sepia Detailed Table
 *
 * Renders the per-column results of Sepia, the immunohistochemistry (IHC)
 * benchmark. Each of the 22 evaluation columns has its own primary metric
 * (mPQ, mF1, Dice, QWK, balanced accuracy, AUROC or Spearman), all higher is
 * better, so no average score is shown: the board is ordered by the official
 * unweighted mean rank across columns (lower is better).
 *
 * Two views:
 *   - Score (default): primary metric with its 95% bootstrap interval
 *   - Rank: the model's rank in each column
 *
 * When columns are filtered, a second summary column gives the mean rank over
 * the shown columns and the table is ordered by it. Per-column ranks are the
 * official ones (among all models scored on every column), so that mean matches
 * the per-task-family boards of the official leaderboard.
 *
 * Used by: app/benchmarks/[id]/page.tsx (benchmark ID "sepia")
 */

import React, { useCallback, useMemo, useState } from "react";
import Link from "next/link";
import { ChevronDown } from "lucide-react";
import type { Model, Task, Result } from "@/types";
import type { TaskValueStats } from "@/lib/utils";
import { cn, formatMetricLabel, formatNumber, getValueColor } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { MultiSelectDropdown } from "@/components/ui/multi-select-dropdown";
import { Input } from "@/components/ui/input";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useTaskFiltering } from "@/hooks/useTaskFiltering";
import {
  buildOrganOptions,
  buildCategoryOptions,
  TD_MODEL_CLASSES,
  TD_AVG_CLASSES,
} from "@/lib/tableUtils";

const AGGREGATE_TASK_ID = "sepia_aggregate";
const LEADERBOARD_URL = "https://wearewaiv.github.io/sepia/leaderboard/";

type SepiaView = "score" | "rank";

const VIEW_OPTIONS: { value: SepiaView; label: string }[] = [
  { value: "score", label: "Score (95% CI)" },
  { value: "rank", label: "Rank" },
];

interface SepiaDetailedTableProps {
  models: Model[];
  tasks: Task[];
  results: Result[];
  modelRankings: { modelId: string; overallRank: number }[];
}

export function SepiaDetailedTable({
  models,
  tasks,
  results,
}: SepiaDetailedTableProps) {
  const [view, setView] = useState<SepiaView>("score");
  const [search, setSearch] = useState("");

  // Official mean rank per model, from the virtual aggregate row.
  const officialRank = useMemo(() => {
    const map = new Map<string, number>();
    for (const r of results) {
      if (r.taskId === AGGREGATE_TASK_ID) map.set(r.modelId, r.value);
    }
    return map;
  }, [results]);

  // modelId -> taskId -> result
  const resultsMap = useMemo(() => {
    const map = new Map<string, Map<string, Result>>();
    for (const r of results) {
      if (r.taskId === AGGREGATE_TASK_ID) continue;
      if (!map.has(r.modelId)) map.set(r.modelId, new Map());
      map.get(r.modelId)!.set(r.taskId, r);
    }
    return map;
  }, [results]);

  // Keep the official column order (grouped by task family), not A→Z.
  const taskOrder = useMemo(
    () => new Map(tasks.map((t, index) => [t.id, index])),
    [tasks]
  );
  const sortFn = useCallback(
    (a: Task, b: Task) =>
      (taskOrder.get(a.id) ?? 0) - (taskOrder.get(b.id) ?? 0),
    [taskOrder]
  );
  const taskNameById = useMemo(
    () => new Map(tasks.map((t) => [t.id, t.name])),
    [tasks]
  );

  const {
    filteredTasks: baseFilteredTasks,
    organs,
    categories,
    availableOrgans,
    availableCategories,
  } = useTaskFiltering(tasks, { sortFn });

  const filteredTasks = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return baseFilteredTasks;
    return baseFilteredTasks.filter((t) =>
      `${t.name} ${t.marker ?? ""}`.toLowerCase().includes(q)
    );
  }, [baseFilteredTasks, search]);

  const isFiltered = filteredTasks.length !== tasks.length;

  // Consecutive columns of the same task family share one header cell.
  const familySpans = useMemo(() => {
    const spans: { family: string; count: number }[] = [];
    for (const task of filteredTasks) {
      const family = String(task.category);
      const last = spans[spans.length - 1];
      if (last && last.family === family) last.count += 1;
      else spans.push({ family, count: 1 });
    }
    return spans;
  }, [filteredTasks]);

  // Per-column min/max of the displayed quantity, for the cell colours.
  const columnStats = useMemo(() => {
    const stats = new Map<string, TaskValueStats>();
    for (const task of filteredTasks) {
      let min = Infinity;
      let max = -Infinity;
      for (const byTask of resultsMap.values()) {
        const r = byTask.get(task.id);
        if (!r) continue;
        const v = view === "rank" ? r.rank : r.value;
        if (v < min) min = v;
        if (v > max) max = v;
      }
      // Ranks are lower-is-better: swapping min and max flips the scale.
      if (min <= max) {
        stats.set(task.id, view === "rank" ? { min: max, max: min } : { min, max });
      }
    }
    return stats;
  }, [filteredTasks, resultsMap, view]);

  // Mean rank over the shown columns, for models scored on all of them.
  const shownMeanRank = useMemo(() => {
    const map = new Map<string, number>();
    if (filteredTasks.length === 0) return map;
    for (const [modelId, byTask] of resultsMap) {
      let sum = 0;
      let complete = true;
      for (const task of filteredTasks) {
        const r = byTask.get(task.id);
        if (!r || !r.rank) {
          complete = false;
          break;
        }
        sum += r.rank;
      }
      if (complete) map.set(modelId, sum / filteredTasks.length);
    }
    return map;
  }, [filteredTasks, resultsMap]);

  const sortedModels = useMemo(() => {
    const official = (m: Model) => officialRank.get(m.id) ?? Infinity;
    const primary = (m: Model) =>
      isFiltered ? shownMeanRank.get(m.id) ?? Infinity : official(m);
    return models
      .filter((m) => officialRank.has(m.id))
      .sort((a, b) => primary(a) - primary(b) || official(a) - official(b));
  }, [models, officialRank, shownMeanRank, isFiltered]);

  const organOptions = buildOrganOptions(availableOrgans);
  const categoryOptions = buildCategoryOptions(availableCategories);
  const viewLabel = VIEW_OPTIONS.find((o) => o.value === view)?.label ?? view;

  return (
    <div>
      {/* Filters */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="outline" className="justify-between min-w-[160px]">
              <span className="truncate">{viewLabel}</span>
              <ChevronDown className="ml-2 h-4 w-4 shrink-0 opacity-50" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start">
            <DropdownMenuRadioGroup
              value={view}
              onValueChange={(v) => setView(v as SepiaView)}
            >
              {VIEW_OPTIONS.map((opt) => (
                <DropdownMenuRadioItem key={opt.value} value={opt.value}>
                  {opt.label}
                </DropdownMenuRadioItem>
              ))}
            </DropdownMenuRadioGroup>
          </DropdownMenuContent>
        </DropdownMenu>

        <MultiSelectDropdown
          label="Task Type"
          options={categoryOptions}
          selectedIds={categories.selected}
          onToggle={categories.toggle}
          onSelectAll={categories.selectAll}
          onClearAll={categories.clearAll}
        />
        <MultiSelectDropdown
          label="Indications"
          options={organOptions}
          selectedIds={organs.selected}
          onToggle={organs.toggle}
          onSelectAll={organs.selectAll}
          onClearAll={organs.clearAll}
        />
        <Input
          type="search"
          placeholder="Search datasets or markers…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="h-9 w-56"
        />
      </div>

      <p className="mb-3 text-sm text-muted-foreground">
        Showing {filteredTasks.length} of {tasks.length} evaluation columns.
        Each column reports its own primary metric (higher is better) with a
        95% bootstrap confidence interval, so scores are not comparable across
        columns. Models are ordered by the official mean rank across all{" "}
        {tasks.length} columns (lower is better)
        {isFiltered
          ? "; while columns are filtered, by their mean rank over the shown columns."
          : "."}{" "}
        Columns tagged <span className="font-medium">ext</span> are external
        test sets: heads trained on the named dataset are scored on a cohort
        they never saw. See the{" "}
        <a
          href={LEADERBOARD_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="text-primary hover:underline"
        >
          official leaderboard
        </a>{" "}
        for per-dataset details. The HER2 cross-scanner robustness board is a
        separate benchmark:{" "}
        <Link
          href="/benchmarks/sepia_her2_robustness"
          className="text-primary hover:underline"
        >
          Sepia HER2 Robustness
        </Link>
        .
      </p>

      <div className="overflow-x-auto overflow-y-auto max-h-[65vh] border rounded-lg">
        <table className="w-full border-collapse text-sm">
          <thead className="sticky top-0 z-20">
            <tr className="bg-muted">
              <th className="sticky left-0 z-30 bg-muted" />
              <th className="bg-muted" colSpan={isFiltered ? 2 : 1} />
              {familySpans.map((span, index) => (
                <th
                  key={`${span.family}-${index}`}
                  colSpan={span.count}
                  className="border-l border-b px-2 py-1 text-center text-[11px] font-medium uppercase tracking-wide text-muted-foreground bg-muted whitespace-nowrap"
                >
                  {span.family}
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
                    all {tasks.length} columns
                  </div>
                </div>
              </th>
              {isFiltered && (
                <th className="px-2 py-2 text-center font-semibold min-w-[80px] bg-muted">
                  <div className="text-xs leading-tight">
                    Mean rank
                    <div className="text-[10px] text-muted-foreground font-normal mt-0.5">
                      {filteredTasks.length} shown
                    </div>
                  </div>
                </th>
              )}
              {filteredTasks.map((task) => (
                <th
                  key={task.id}
                  className="px-2 py-2 text-center font-semibold min-w-[104px] max-w-[130px] bg-muted align-top"
                >
                  <div className="text-xs whitespace-normal leading-tight">
                    {task.name}
                    {task.externalOf && (
                      <span
                        className="ml-1 rounded bg-amber-100 px-1 text-[9px] font-medium text-amber-800"
                        title={`External test set of ${taskNameById.get(task.externalOf) ?? task.externalOf}`}
                      >
                        ext
                      </span>
                    )}
                  </div>
                  <div className="text-[10px] text-muted-foreground font-normal mt-0.5">
                    {view === "rank" ? "Rank" : formatMetricLabel(task.metric)}
                  </div>
                  {task.marker && (
                    <div className="text-[10px] text-muted-foreground font-normal leading-tight">
                      {task.marker}
                    </div>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filteredTasks.length === 0 && (
              <tr>
                <td
                  colSpan={2}
                  className="px-3 py-6 text-center text-muted-foreground"
                >
                  No evaluation column matches the current filters.
                </td>
              </tr>
            )}
            {filteredTasks.length > 0 &&
              sortedModels.map((model, sortIdx) => {
                const modelResults = resultsMap.get(model.id);
                const official = officialRank.get(model.id);
                const shown = shownMeanRank.get(model.id);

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
                      {official !== undefined ? formatNumber(official, 2) : "-"}
                    </td>
                    {isFiltered && (
                      <td className={TD_AVG_CLASSES}>
                        {shown !== undefined ? formatNumber(shown, 2) : "-"}
                      </td>
                    )}
                    {filteredTasks.map((task) => {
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
                      const value = view === "rank" ? result.rank : result.value;
                      const hasInterval =
                        view === "score" &&
                        result.ciLower !== undefined &&
                        result.ciUpper !== undefined;
                      return (
                        <td
                          key={task.id}
                          className={cn(
                            "px-2 py-2 text-center tabular-nums",
                            getValueColor(value, columnStats.get(task.id))
                          )}
                        >
                          <div className="flex flex-col items-center leading-tight">
                            <span className="font-medium">
                              {view === "rank"
                                ? formatNumber(value, Number.isInteger(value) ? 0 : 1)
                                : formatNumber(value, 4)}
                            </span>
                            {hasInterval && (
                              <span className="text-[9px] text-muted-foreground opacity-80 whitespace-nowrap">
                                [{formatNumber(result.ciLower!, 4)}–
                                {formatNumber(result.ciUpper!, 4)}]
                              </span>
                            )}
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
