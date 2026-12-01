import resultsData from "@/data/results.json";
import models from "@/data/models.json";
import type { Result } from "@/types";

/** Row-level citations for curated primary-table additions. */
export function ResultSources({ benchmarkId, modelId }: { benchmarkId?: string; modelId?: string }) {
  const groups = new Map<string, { url: string; protocol: string; models: Set<string>; date: string }>();
  for (const result of resultsData as Result[]) {
    if (!result.sourceUrl || !result.protocol || (benchmarkId && result.source !== benchmarkId) || (modelId && result.modelId !== modelId)) continue;
    const key = `${result.sourceUrl}|${result.protocol}`;
    if (!groups.has(key)) groups.set(key, { url: result.sourceUrl, protocol: result.protocol, models: new Set(), date: result.retrievedAt });
    groups.get(key)!.models.add(result.modelId);
  }
  if (!groups.size) return null;
  return <details className="mt-6 rounded-xl border bg-card p-5 text-sm">
    <summary className="cursor-pointer font-semibold">Sources & protocols for curated leaderboard results</summary>
    <p className="mt-3 text-xs text-muted-foreground">Matched partial results remain in task tables; incomplete panels do not receive a full-benchmark rank.</p>
    <ul className="mt-4 space-y-4">
      {[...groups.entries()].map(([key, group]) => <li key={key}>
        <p>{group.protocol}</p>
        {!modelId && <p className="mt-1 text-xs text-muted-foreground">{[...group.models].map(id => models.find(m => m.id === id)?.name ?? id).join(", ")}</p>}
        <a href={group.url} className="mt-1 inline-block text-primary underline underline-offset-4" target="_blank" rel="noopener noreferrer">Source · checked {group.date}</a>
      </li>)}
    </ul>
  </details>;
}
