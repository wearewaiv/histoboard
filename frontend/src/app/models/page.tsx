"use client";

/**
 * Models Browser Page (/models)
 *
 * Card grid of all foundation models with attribute filters (size, license,
 * training method, etc.) and text search. Each card shows the model's metadata
 * and a summary of its benchmark rankings.
 */

import React, { useMemo, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ExternalLink, Search } from "lucide-react";
import { cn } from "@/lib/utils";
import { useModelAttributeFilters } from "@/hooks/useModelAttributeFilters";
import { ModelAttributeFilterBar } from "@/components/filters/ModelAttributeFilterBar";
import { getLicenseLabel, getPublicationTypeLabel } from "@/lib/modelFilters";

import modelsData from "@/data/models.json";
import rankingsData from "@/data/rankings.json";
import evaluationsData from "@/data/evaluations.json";

import type { Model } from "@/types";
import { BENCHMARK_REFS, getMedal, computeBenchmarkRanks } from "@/lib/benchmarkConfig";

const models = [...(modelsData as Model[])].sort((a, b) => a.name.localeCompare(b.name));
const rankings = rankingsData as Record<string, Record<string, { avgRank: number; taskCount: number }>>;

export default function ModelsPage() {
  const [searchQuery, setSearchQuery] = useState("");
  const attributeFilters = useModelAttributeFilters(models);

  // Apply search on top of attribute-filtered models
  const filteredModels = useMemo(() => {
    let result = attributeFilters.filteredByAttributes;

    if (searchQuery.trim()) {
      const query = searchQuery.toLowerCase();
      result = result.filter(
        (model) =>
          model.name.toLowerCase().includes(query) ||
          model.organization.toLowerCase().includes(query) ||
          model.architecture.toLowerCase().includes(query)
      );
    }

    return result;
  }, [attributeFilters.filteredByAttributes, searchQuery]);

  // Compute integer ranks per benchmark
  const benchmarkRanks = useMemo(() => computeBenchmarkRanks(rankings), []);

  return (
    <div className="container mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="text-xl sm:text-2xl md:text-3xl font-bold">Models</h1>
        <p className="mt-2 text-sm sm:text-base text-muted-foreground">
          Browse {models.length} pathology foundation models and their benchmark
          performance
        </p>
        <p className="mt-3 text-sm text-muted-foreground">
          For a broader overview, explore the{" "}
          <a href="https://pathologyfms.github.io/" target="_blank" rel="noopener noreferrer" className="text-primary underline underline-offset-4">Pathology Foundation Models catalog</a>.
        </p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <ModelAttributeFilterBar filters={attributeFilters}>
            {/* Search */}
            <div className="relative min-w-[200px] max-w-[300px]">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <Input
                type="text"
                placeholder="Search..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-10 h-9"
              />
            </div>

            <span className="text-sm text-muted-foreground">
              ({filteredModels.length}/{models.length} models)
            </span>
          </ModelAttributeFilterBar>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {filteredModels.map((model) => {
          const hasRankings = BENCHMARK_REFS.some(
            (b) => benchmarkRanks[b.id]?.ranks.has(model.id)
          );

          return (
            <Card key={model.id} className="flex min-w-0 flex-col">
              <CardHeader>
                <div className="flex flex-wrap justify-between items-start gap-3">
                  <div>
                    <CardTitle className="text-lg">{model.name}</CardTitle>
                    <p className="text-sm text-muted-foreground">
                      {model.organization}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {model.license && (
                      <Badge
                        variant="outline"
                        className={cn(
                          "text-xs whitespace-nowrap",
                          model.license === "open-source" && "bg-green-500/20 border-green-500 text-green-700",
                          model.license === "non-commercial" && "bg-yellow-500/20 border-yellow-500 text-yellow-700",
                          model.license === "closed-source" && "bg-red-500/20 border-red-500 text-red-700"
                        )}
                      >
                        {getLicenseLabel(model.license)}
                      </Badge>
                    )}
                    {model.publicationType && (
                      <Badge
                        variant="outline"
                        className={cn(
                          "text-xs whitespace-nowrap",
                          model.publicationType === "peer-reviewed" && "bg-blue-500/20 border-blue-500 text-blue-700",
                          model.publicationType === "preprint" && "bg-purple-500/20 border-purple-500 text-purple-700",
                          model.publicationType === "blog" && "bg-orange-500/20 border-orange-500 text-orange-700"
                        )}
                      >
                        {getPublicationTypeLabel(model.publicationType)}
                      </Badge>
                    )}
                  </div>
                </div>
              </CardHeader>
              <CardContent className="flex flex-1 flex-col">
                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between gap-3">
                    <dt className="text-muted-foreground">Architecture</dt>
                    <dd className="font-medium text-right">{model.architecture}</dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-muted-foreground">Parameters</dt>
                    <dd className="font-medium">{model.params}</dd>
                  </div>
                  {model.trainingMethod && (
                    <div className="flex justify-between gap-3">
                      <dt className="text-muted-foreground">Training Method</dt>
                      <dd className="font-medium text-right">{model.trainingMethod}</dd>
                    </div>
                  )}
                  <div className="flex justify-between gap-3">
                    <dt className="text-muted-foreground">Training Data</dt>
                    <dd className="font-medium text-right max-w-[60%] truncate">
                      {model.pretrainingData}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-3">
                    <dt className="text-muted-foreground">Release Date</dt>
                    <dd className="font-medium">{model.publicationDate}</dd>
                  </div>
                </dl>

                {model.notes && <p className="mt-4 line-clamp-3 text-xs leading-relaxed text-muted-foreground">{model.notes}</p>}
                {evaluationsData.some(group => group.rows.some(row => row.modelId === model.id)) && <p className="mt-3 text-xs font-medium text-primary">Published protocol-specific evaluations available</p>}
                {!hasRankings && <p className="mt-3 text-xs text-muted-foreground">No matched main-leaderboard results</p>}
                {/* Benchmark Rankings */}
                {hasRankings && (
                  <div className="mt-4 pt-4 border-t space-y-2">
                    <p className="text-xs text-muted-foreground font-medium">Benchmark Rankings</p>
                    <div className="flex flex-wrap gap-2">
                      {BENCHMARK_REFS.map((benchmark) => {
                        const data = benchmarkRanks[benchmark.id];
                        if (!data) return null;

                        const rank = data.ranks.get(model.id);
                        if (rank === undefined) return null;

                        const medal = getMedal(rank);

                        return (
                          <Badge
                            key={benchmark.id}
                            variant="outline"
                            className={cn(
                              rank === 1 && "bg-yellow-500/20 border-yellow-500",
                              rank === 2 && "bg-gray-400/20 border-gray-400",
                              rank === 3 && "bg-amber-600/20 border-amber-600"
                            )}
                          >
                            {medal && <span className="mr-1">{medal}</span>}
                            {benchmark.name}: {rank}/{data.total}
                          </Badge>
                        );
                      })}
                    </div>
                  </div>
                )}

                <div className="mt-4 flex flex-wrap gap-2">
                  {model.paperUrl && (
                    <a
                      href={model.paperUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Badge variant="outline" className="cursor-pointer">
                        <ExternalLink className="mr-1 h-3 w-3" />
                        Paper
                      </Badge>
                    </a>
                  )}
                  {model.blogUrl && (
                    <a
                      href={model.blogUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Badge variant="outline" className="cursor-pointer">
                        <ExternalLink className="mr-1 h-3 w-3" />
                        Blog
                      </Badge>
                    </a>
                  )}
                  {model.codeUrl && (
                    <a
                      href={model.codeUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Badge variant="outline" className="cursor-pointer">
                        <ExternalLink className="mr-1 h-3 w-3" />
                        Code
                      </Badge>
                    </a>
                  )}
                  {model.weightsUrl && (
                    <a
                      href={model.weightsUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Badge variant="outline" className="cursor-pointer">
                        <ExternalLink className="mr-1 h-3 w-3" />
                        Weights
                      </Badge>
                    </a>
                  )}
                  {model.datasetUrl && (
                    <a
                      href={model.datasetUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      <Badge variant="outline" className="cursor-pointer">
                        <ExternalLink className="mr-1 h-3 w-3" />
                        Dataset
                      </Badge>
                    </a>
                  )}
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
