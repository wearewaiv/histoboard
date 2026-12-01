import Link from "next/link";
import models from "@/data/models.json";
import benchmarks from "@/data/benchmarks.json";
import evaluationsData from "@/data/evaluations.json";
import type { ReportedEvaluation } from "@/types/evaluations";

const evaluations = evaluationsData as ReportedEvaluation[];
const names = new Map(models.map((model) => [model.id, model.name]));

export function ReportedEvaluations({ benchmarkId, modelId }: { benchmarkId?: string; modelId?: string }) {
  const groups = evaluations
    .filter((group) => !benchmarkId || group.benchmarkId === benchmarkId)
    .map((group) => ({ ...group, rows: group.rows.filter((row) => !modelId || row.modelId === modelId) }))
    .filter((group) => group.rows.length > 0);
  if (!groups.length) return null;

  return (
    <section className="mt-8 space-y-4" aria-label="Published evaluations">
      <div>
        <h2 className="text-xl font-semibold">Published evaluations</h2>
        <p className="mt-2 max-w-3xl text-sm text-muted-foreground">
          Results from model papers and cards, grouped by evaluation protocol.
          Subsets, alternative metrics and research checkpoints are shown separately
          and do not enter the main leaderboard or scaling plots.
        </p>
      </div>
      {groups.map((group) => (
        <details key={group.id} open={Boolean(modelId)} className="rounded-xl border bg-card p-5">
          <summary className="cursor-pointer font-semibold">
            {group.title}
            <span className="ml-2 text-sm font-normal text-muted-foreground">{group.rows.length} {group.rows.length === 1 ? "entry" : "entries"}</span>
          </summary>
          <div className="mt-4 space-y-3">
            <p className="text-sm">{group.protocol}</p>
            <p className="text-sm text-muted-foreground">{group.notes}</p>
            <div className="overflow-x-auto rounded-lg border">
              <table className="w-full text-sm">
                <caption className="sr-only">{group.title}</caption>
                <thead className="bg-muted">
                  <tr>
                    <th scope="col" className="p-3 text-left">Model / checkpoint</th>
                    {group.columns.map((column) => <th key={column.id} scope="col" className="p-3 text-right whitespace-nowrap">{column.label}<span className="block text-xs font-normal text-muted-foreground">{column.metric}</span></th>)}
                  </tr>
                </thead>
                <tbody>
                  {group.rows.map((row) => (
                    <tr key={`${row.modelId}-${row.variant ?? "default"}`} className="border-t">
                      <th scope="row" className="p-3 text-left font-medium min-w-48">
                        <Link className="text-primary hover:underline" href={`/models/${row.modelId}`}>{names.get(row.modelId)}</Link>
                        {row.variant && <span className="block text-xs font-normal text-muted-foreground">{row.variant}</span>}
                      </th>
                      {group.columns.map((column) => (
                        <td key={column.id} className="p-3 text-right tabular-nums whitespace-nowrap">
                          {row.values[column.id] === undefined ? "—" : row.values[column.id].toFixed(4)}
                          {row.uncertainty?.[column.id] !== undefined && <span className="block text-xs text-muted-foreground">± {row.uncertainty[column.id].toFixed(4)} ({row.uncertaintyLabel})</span>}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground">
              <a className="text-primary underline underline-offset-4" href={group.sourceUrl} target="_blank" rel="noopener noreferrer">Original source</a>
              {group.additionalSources?.map((url, index) => <a key={url} className="text-primary underline underline-offset-4" href={url} target="_blank" rel="noopener noreferrer">Supporting source {index + 1}</a>)}
              {modelId && <Link className="text-primary underline underline-offset-4" href={`/benchmarks/${group.benchmarkId}`}>{benchmarks.find((benchmark) => benchmark.id === group.benchmarkId)?.shortName}</Link>}
              <span>Checked {group.retrievedAt}</span>
            </p>
          </div>
        </details>
      ))}
    </section>
  );
}
