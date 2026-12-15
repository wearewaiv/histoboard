"use client";

/**
 * Home Page (/)
 *
 * Dashboard landing page showing summary statistics (model/benchmark/task counts),
 * champion podiums (top 3 models per benchmark), and an animated stat counter.
 */

import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Trophy, Database, BarChart3 } from "lucide-react";

import modelsData from "@/data/models.json";
import tasksData from "@/data/tasks.json";
import benchmarksData from "@/data/benchmarks.json";
import rankingsData from "@/data/rankings.json";

import type { Model, Task, Benchmark } from "@/types";
import { countUniqueOrgans } from "@/lib/organGroups";
import { computeBenchmarkRanks } from "@/lib/benchmarkConfig";
import { useEffect, useRef } from "react";

const models = modelsData as Model[];
const tasks = tasksData as Task[];
const benchmarks = benchmarksData as Benchmark[];
const rankings = rankingsData as Record<string, Record<string, { avgRank: number; taskCount: number }>>;

export default function HomePage() {
  const stats = {
    models: models.length,
    tasks: tasks.length,
    benchmarks: benchmarks.length,
    organs: countUniqueOrgans(tasks),
  };

  // Models to exclude from rankings (e.g., benchmark-specific baselines)
  const EXCLUDED_MODEL_IDS = new Set(["hest_uni_1_5"]);

  // Pre-compute benchmark ranks using the shared utility (respects avgScore and
  // scoreHigherIsBetter per benchmark, e.g. THUNDER uses official rank sum)
  const benchmarkRanks = computeBenchmarkRanks(rankings);

  // Get top N models for a benchmark, using pre-computed benchmark-aware ranks.
  // Returns at most maxDisplay models sorted by rank (ties preserved in rank order).
  const getTopModels = (benchmarkId: string, maxDisplay: number = 4) => {
    const rankData = benchmarkRanks[benchmarkId];
    if (!rankData) return [];
    return [...rankData.ranks.entries()]
      .filter(([modelId]) => !EXCLUDED_MODEL_IDS.has(modelId))
      .sort((a, b) => a[1] - b[1])
      .slice(0, maxDisplay)
      .map(([modelId, rank]) => ({
        modelId,
        rank,
        avgRank: rankings[benchmarkId]?.[modelId]?.avgRank ?? 0,
        model: models.find(m => m.id === modelId),
      }));
  };

  // Get top 4 for each benchmark, sorted A→Z by shortName
  const podiums = [...benchmarks]
    .sort((a, b) => a.shortName.localeCompare(b.shortName))
    .map(benchmark => ({
      benchmark,
      topModels: getTopModels(benchmark.id, 4),
    }));

  // Podium Card Component (shows top 3 with medals)
  const PodiumCard = ({ benchmark, topModels }: { benchmark: Benchmark; topModels: ReturnType<typeof getTopModels> }) => {
    if (topModels.length === 0) return null;

    return (
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm font-medium text-muted-foreground">
            <Link href={`/benchmarks/${benchmark.id}`} className="hover:text-primary">{benchmark.shortName} ↗</Link>
            {(benchmark.id === "pathorob" ||
              benchmark.id === "plism" ||
              benchmark.id === "croma" ||
              benchmark.id === "sepia_her2_robustness") && (
              <span className="ml-1 text-[10px]">(robustness)</span>
            )}
            {benchmark.id === "sepia" && (
              <span className="ml-1 text-[10px]">(IHC)</span>
            )}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-1.5">
          {topModels.map((entry) => (
            <div key={entry.modelId} className="flex items-center gap-2">
              <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold tabular-nums ${entry.rank === 1 ? "bg-[#FF5A60]/10 text-[#b92f44]" : "bg-hematoxylin-50 text-muted-foreground"}`}>{entry.rank}</span>
              <Link
                href={`/models/${entry.modelId}`}
                className="text-sm font-medium text-primary hover:underline truncate"
              >
                {entry.model?.name || entry.modelId}
              </Link>
            </div>
          ))}
        </CardContent>
      </Card>
    );
  };

  return (
    <div className="container mx-auto px-4 py-8">
      <section className="research-hero mb-8 overflow-hidden rounded-3xl border border-hematoxylin-200 bg-white p-7 sm:p-12 lg:p-16">
        <div className="relative z-10 max-w-3xl">
          <p className="mb-6 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-hematoxylin-600"><span className="h-2 w-2 rounded-full bg-[#FF5A60]" />Waiv · Open research</p>
          <h1 className="max-w-2xl text-4xl font-semibold leading-[1.08] tracking-tight text-hematoxylin-900 sm:text-5xl lg:text-6xl">Pathology models,<br /><span className="text-primary">in perspective.</span></h1>
          <p className="mt-6 max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">Compare foundation models across independent benchmarks. Explore the results, understand the protocols, and find the evidence behind each score.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/leaderboard"><Button size="lg">Explore the leaderboard <span className="ml-3">↗</span></Button></Link>
            <Link href="/models"><Button variant="outline" size="lg">Browse models</Button></Link>
          </div>
        </div>
      </section>

      {/* Stats */}
      <section className="mb-12 grid gap-4 grid-cols-2 md:grid-cols-4">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Models</CardTitle>
            <Database className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold tracking-tight text-hematoxylin-800">{stats.models}</div>
            <p className="text-xs text-muted-foreground">
              Foundation models cataloged
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Tasks</CardTitle>
            <BarChart3 className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold tracking-tight text-hematoxylin-800">{stats.tasks}</div>
            <p className="text-xs text-muted-foreground">
              Benchmark tasks tracked
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Benchmarks</CardTitle>
            <Trophy className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold tracking-tight text-hematoxylin-800">{stats.benchmarks}</div>
            <p className="text-xs text-muted-foreground">Data sources</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Organs</CardTitle>
            <svg
              className="h-4 w-4 text-muted-foreground"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z"
              />
            </svg>
          </CardHeader>
          <CardContent>
            <div className="text-3xl font-semibold tracking-tight text-hematoxylin-800">{stats.organs}</div>
            <p className="text-xs text-muted-foreground">Tissue types covered</p>
          </CardContent>
        </Card>
      </section>

      {/* Champion Board */}
      <section className="mb-12">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <h2 className="inline-flex items-center gap-2 text-2xl font-bold">
            Benchmark leaders
          </h2>
          <Link href="/benchmarks" className="text-sm font-medium text-primary hover:underline">Explore all benchmarks ↗</Link>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {podiums.map(({ benchmark, topModels }) => (
            <PodiumCard key={benchmark.id} benchmark={benchmark} topModels={topModels} />
          ))}
        </div>
      </section>

      {/* Visitor Map */}
      <VisitorMap />
    </div>
  );
}

// The mapmyvisitors script uses document.write(), which only works during
// initial HTML parsing. An <iframe srcDoc> gives the script a fresh document
// that is being parsed, so document.write() works correctly.
// No sandbox attribute — sandbox was blocking script execution and navigation.

function VisitorMap() {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const script = document.createElement("script");
    script.type = "text/javascript";
    script.id = "mapmyvisitors";
    script.src =
      "https://mapmyvisitors.com/map.js?cl=7678b9&w=410&t=tt&d=dJDHJ3-hyo0XeVx6oc7STY3ihPbjvz2CHCOP4-j6XOo&co=ffffff&cmo=fa5b63&cmn=fa5b63&ct=0a0000";
    script.async = true;

    containerRef.current.appendChild(script);

    return () => {
      if (containerRef.current) containerRef.current.innerHTML = "";
    };
  }, []);

  return (
    <section className="mb-8">
      <h2 className="mb-6 text-center text-xl font-bold">
        Visitors from around the world
      </h2>

      <div
        ref={containerRef}
        className="flex justify-center"
      />
    </section>
  );
}