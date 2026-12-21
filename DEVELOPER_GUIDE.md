# Developer Guide

This guide helps you get oriented in the Histoboard codebase and explains how to add new features.

## Getting Started

### Prerequisites

- **Node.js 20.9+** (recommended: use [nvm](https://github.com/nvm-sh/nvm))
- **npm** (comes with Node.js)
- **Python 3.10+** (only if working on the scraper)

### Setup

```bash
git clone https://github.com/wearewaiv/histoboard.git
cd histoboard/frontend
npm install
```

### Development Server

```bash
npm run dev
```

Visit `http://localhost:3000`. Pages hot-reload on file changes.

### Production Build

```bash
npm run build
```

This runs TypeScript checking and generates a static export in `frontend/out/`. If the build fails, it's usually a TypeScript error — check the terminal output.

### Type Checking (without building)

```bash
npx tsc --noEmit
```

## Codebase Organization

### Import Aliases

All imports use `@/` as an alias for `frontend/src/`:

```typescript
import { cn } from "@/lib/utils";           // → src/lib/utils.ts
import type { Model } from "@/types";        // → src/types/index.ts
import { useSetToggle } from "@/hooks";      // → src/hooks/index.ts
```

### File Naming Conventions

- **Pages**: `app/{route}/page.tsx` (Next.js convention)
- **Components**: PascalCase (e.g., `LeaderboardTable.tsx`)
- **Hooks**: camelCase with `use` prefix (e.g., `useSetToggle.ts`)
- **Libraries**: camelCase (e.g., `vegaSpecBuilder.ts`)
- **Types**: `index.ts` for core types, named files for specialized types

### Where Things Live

| I want to... | Look in... |
|---|---|
| Add or modify a page | `app/` |
| Change table rendering | `components/tables/` |
| Modify chart behavior | `components/charts/` + `lib/vegaSpecBuilder.ts` |
| Change filter logic | `hooks/useTaskFiltering.ts` or `hooks/useModelAttributeFilters.ts` |
| Add a utility function | `lib/` (keep it pure — no React imports) |
| Change types | `types/index.ts` |
| Update benchmark data | `data/*.json` |

## Adding a New Benchmark

### Step 1: Add Data

Add entries to the three JSON files in `frontend/src/data/`:

**`benchmarks.json`** — Add a benchmark definition:
```json
{
  "id": "mybench",
  "name": "My Benchmark",
  "shortName": "MyBench",
  "category": ["pathology", "slide-level"],
  "url": "https://github.com/org/mybench",
  "organs": ["breast", "lung"],
  "taskCount": 15,
  "description": "Description of what the benchmark evaluates."
}
```

**`tasks.json`** — Add one entry per evaluation task:
```json
{
  "id": "mybench_task1",
  "benchmarkId": "mybench",
  "name": "Breast Cancer Detection",
  "organ": "breast",
  "metric": "balanced_accuracy",
  "category": "classification"
}
```

**`results.json`** — Add one entry per (model, task) pair:
```json
{
  "modelId": "bioptimus_h_optimus_0",
  "taskId": "mybench_task1",
  "value": 0.872,
  "rank": 3,
  "source": "mybench",
  "retrievedAt": "2025-06-01"
}
```

**`rankings.json`** — Add pre-computed average ranks:
```json
{
  "mybench": {
    "bioptimus_h_optimus_0": { "avgRank": 2.5, "taskCount": 15 },
    "paige_virchow2": { "avgRank": 1.8, "taskCount": 15 }
  }
}
```

### Step 2: Create a Table Component

Create `frontend/src/components/tables/MyBenchDetailedTable.tsx`:

```typescript
"use client";

import React from "react";
import Link from "next/link";
import type { Model, Task, Result } from "@/types";
import { cn, formatNumber, getValueColor } from "@/lib/utils";
import { MultiSelectDropdown } from "@/components/ui/multi-select-dropdown";
import { useTaskFiltering } from "@/hooks";
import { useDetailedTableData } from "@/hooks/useDetailedTableData";

interface MyBenchDetailedTableProps {
  models: Model[];
  tasks: Task[];
  results: Result[];
  modelRankings: { modelId: string; overallRank: number }[];
}

export function MyBenchDetailedTable({
  models,
  tasks,
  results,
}: MyBenchDetailedTableProps) {
  // Filter tasks by organs, categories, and task names
  const {
    filteredTasks,
    organs,
    categories,
    taskNames,
    availableOrgans,
    availableCategories,
    availableTaskNames,
  } = useTaskFiltering(tasks);

  // Compute rankings, averages, and sort models
  const { resultsMap, taskStats, modelAvgRanks, modelAvgValues, sortedModels } =
    useDetailedTableData({ models, filteredTasks, results });

  return (
    <div>
      {/* Filter dropdowns */}
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <MultiSelectDropdown
          label="Indications"
          options={availableOrgans
            .map((o) => ({ id: o, label: o.charAt(0).toUpperCase() + o.slice(1) }))
            .sort((a, b) => a.label.localeCompare(b.label))}
          selectedIds={organs.selected}
          onToggle={organs.toggle}
          onSelectAll={organs.selectAll}
          onClearAll={organs.clearAll}
        />
        {/* Add more dropdowns as needed */}
      </div>

      {/* Scrollable table */}
      <div className="overflow-x-auto overflow-y-auto max-h-[70vh] border rounded-lg">
        <table className="w-full border-collapse text-sm">
          <thead className="sticky top-0 z-20">
            <tr className="border-b bg-muted">
              <th className="sticky left-0 z-30 bg-muted px-3 py-2 text-left font-semibold min-w-[150px]">
                Model
              </th>
              <th className="px-2 py-2 text-center font-semibold min-w-[70px] bg-muted/80">
                <div className="text-xs leading-tight">Average<br />rank</div>
              </th>
              {filteredTasks.map((task) => (
                <th key={task.id} className="px-2 py-2 text-center font-semibold min-w-[100px] bg-muted">
                  <div className="text-xs whitespace-normal leading-tight">{task.name}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sortedModels.map((model, sortIdx) => {
              const modelResults = resultsMap.get(model.id);
              const hasResults = filteredTasks.some((t) => modelResults?.has(t.id));
              if (!hasResults) return null;
              return (
                <tr key={model.id} className="border-b hover:bg-muted/30 transition-colors">
                  <td className="sticky left-0 z-10 bg-background px-3 py-2 border-r">
                    <div className="flex items-center gap-2">
                      <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-muted text-xs font-medium">
                        {sortIdx + 1}
                      </span>
                      <Link href={`/models/${model.id}`} className="font-medium text-primary hover:underline whitespace-nowrap">
                        {model.name}
                      </Link>
                    </div>
                  </td>
                  <td className="px-2 py-2 text-center tabular-nums bg-muted/30 font-semibold">
                    {modelAvgRanks.get(model.id) !== undefined
                      ? formatNumber(modelAvgRanks.get(model.id)!, 2)
                      : "-"}
                  </td>
                  {filteredTasks.map((task) => {
                    const value = modelResults?.get(task.id)?.value;
                    return (
                      <td
                        key={task.id}
                        className={cn(
                          "px-2 py-2 text-center tabular-nums",
                          value !== undefined && getValueColor(value, taskStats.get(task.id))
                        )}
                      >
                        {value !== undefined ? formatNumber(value, 3) : "-"}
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
```

### Step 3: Register the Table

In `app/benchmarks/[id]/page.tsx`, import and register the component:

```typescript
import { MyBenchDetailedTable } from "@/components/tables/MyBenchDetailedTable";

const benchmarkTableMap = {
  // ... existing entries
  mybench: MyBenchDetailedTable,
};
```

### Step 4: Update Navigation (if needed)

The benchmarks index page (`app/benchmarks/page.tsx`) auto-renders all entries from `benchmarks.json` — no code change needed.

The leaderboard table (`components/tables/LeaderboardTable.tsx`) also reads from `benchmarks.json`, so the new benchmark appears automatically.

## Adding a New Model

Add an entry to `frontend/src/data/models.json`:

```json
{
  "id": "org_model-name",
  "name": "Model Display Name",
  "organization": "Organization Name",
  "architecture": "ViT-L/16",
  "params": "307M",
  "pretrainingData": "Description of training data sources",
  "wsiDataSize": "100K+ WSIs",
  "imageCaptionDataSize": "N/A",
  "histologyPatchesPretraining": false,
  "publicationDate": "2025-01-15",
  "license": "open-source",
  "publicationType": "peer-reviewed",
  "modelType": "vision",
  "trainingMethod": "DINOv2",
  "paperUrl": "https://arxiv.org/abs/...",
  "blogUrl": "",
  "codeUrl": "https://github.com/...",
  "weightsUrl": "https://huggingface.co/...",
  "datasetUrl": ""
}
```

**ID convention**: `{organization}_{model-name}` in snake_case (e.g., `bioptimus_h_optimus_0`).

Then add the model's results to `results.json` and its rankings to `rankings.json`.

## Adding a New Page

1. Create `frontend/src/app/{page-name}/page.tsx`
2. Export a default component
3. Add navigation entry in `components/layout/Header.tsx`:

```typescript
const navigation = [
  // ... existing entries
  { name: "My Page", href: "/my-page", icon: SomeIcon },
];
```

For dynamic routes, create `app/{route}/[param]/page.tsx` and export `generateStaticParams()`:

```typescript
export function generateStaticParams() {
  return data.map((item) => ({ param: item.id }));
}
```

## Adding a New Hook

1. Create `frontend/src/hooks/useMyHook.ts`
2. Export the hook and its return type
3. Add to the barrel export in `frontend/src/hooks/index.ts`:

```typescript
export { useMyHook } from "./useMyHook";
export type { UseMyHookReturn } from "./useMyHook";
```

## Adding a New Chart

Charts follow the spec builder pattern:

1. **Build data** — Transform raw data into the format the chart needs (in your component or a lib function)
2. **Build spec** — Use pure functions from `lib/vegaSpecBuilder.ts` to create Vega-Lite spec fragments
3. **Render** — Pass the spec to `<VegaChart>`

```typescript
import { VegaChart } from "@/components/charts/VegaChart";
import { baseSpecShell, buildScatterLayer } from "@/lib/vegaSpecBuilder";

function MyChart({ data }) {
  const spec = useMemo(() => ({
    ...baseSpecShell(),
    layer: [
      buildScatterLayer({ /* options */ }),
    ],
    data: { values: data },
  }), [data]);

  return <VegaChart spec={spec} />;
}
```

`VegaChart` handles dynamic import and SSR avoidance. `VegaChartInner` handles container measurement.

## Common Patterns

### Filter State with `useSetToggle`

```typescript
const organs = useSetToggle(availableOrgans);

// Check membership: O(1)
organs.selected.has("breast");  // true/false

// Toggle a value
organs.toggle("breast");

// Bulk operations
organs.selectAll();
organs.clearAll();
```

### Table Cell Coloring with `getValueColor`

```typescript
import { getValueColor } from "@/lib/utils";

// Returns a Tailwind class string based on relative performance
// Green for top performers, red for bottom, gray for middle
const colorClass = getValueColor(value, taskStats.get(task.id));
// → "bg-emerald-100 text-emerald-800" (top 10%)
// → "bg-red-50 text-red-700" (bottom 10%)
```

### Number Formatting

```typescript
import { formatNumber } from "@/lib/utils";

formatNumber(0.87234, 3);  // "0.872"
formatNumber(2.5, 2);      // "2.50"
formatNumber(1234, 0);     // "1,234"
```

## Common Pitfalls

### Vega-Lite: Cannot Vary dx/dy Per Datum

`xOffset`/`yOffset` encoding with `scale: null` does **not** work for raw pixel offsets on continuous axes. To position text labels at different offsets per point, use **multiple filtered layers** (one per direction). See `lib/vegaSpecBuilder.ts` → `buildTextLabelLayers()`.

### Dynamic Import for SSR-Unsafe Libraries

`vega-embed` accesses `window` and cannot run during server-side rendering. Always use dynamic import:

```typescript
const VegaChartInner = dynamic(() => import("./VegaChartInner"), { ssr: false });
```

### useMemo Dependency Arrays

Always list all dependencies. A common mistake is depending on a `.selected` Set but forgetting that `Set` identity doesn't change when `useSetToggle` returns a new `Set` — it always returns a new `Set`, so this works correctly. But if you create a `Set` inline in your render, wrap it in `useMemo`.

### Set Equality in React

React compares by reference, not by value. Two `Set` objects with the same elements are **not equal**. `useSetToggle` handles this correctly (creates a new Set on every mutation). But if you're comparing Sets manually, use size + subset checks.

## Debugging

### Development Server

```bash
npm run dev
```

Open browser DevTools → Console to see React warnings and errors.

### TypeScript Errors

```bash
npx tsc --noEmit
```

Shows all type errors without building.

### Vega-Lite Charts

Open the [Vega-Lite Editor](https://vega.github.io/editor/) and paste your spec JSON to debug chart rendering issues interactively.

### React DevTools

Install the [React DevTools browser extension](https://react.dev/learn/react-developer-tools) to inspect component props, state, and hook values.

## Build & Deploy

### Static Export

The app is configured for static HTML export in `next.config.ts`:

```typescript
const nextConfig = {
  output: "export",              // Generate static files instead of a Node server
  images: { unoptimized: true }, // Required for static export
  basePath: process.env.NODE_ENV === "production" ? "/histoboard" : "",
};
```

### Build Output

```bash
npm run build
# Output: frontend/out/ (static HTML, JS, CSS)
```

### Deployment

The static files in `frontend/out/` are deployed to **GitHub Pages** via the CI workflow. Any static hosting service works (Cloudflare Pages, Netlify, Vercel static export, etc.).

### Base Path

In production, the app is served at `/histoboard`. The `basePath` config handles this automatically. In development, pages are served at the root (`/`).


## Curated model refresh (December 2026)

To refresh the snapshot of EVA, HEST, PathoROB or THUNDER, run
`python3 scraper/fetch_official_snapshot.py <benchmark>`. It downloads the
official file and records its SHA-256 and date in the manifest. Never edit a
snapshot by hand. Then review the benchmark's `modelMap` and run the refresh.
Model entries listed in the manifest's `models` overwrite `models.json` on every
refresh, so edit those models' notes in the manifest.

`python3 scraper/update_model_refresh.py` applies the reviewed, offline manifest
in `scraper/data/model_refresh_2026_12.json`. It preserves unrelated benchmark
results and recomputes affected task ranks. The manifest contains source URLs,
protocol decisions and SHA-256 fingerprints of the reviewed source snapshots.
CRoMa and Sepia have their own live importers: `python3 scraper/update_croma_data.py`
and `python3 scraper/update_sepia_data.py`.

Partial panels stay in the detailed task tables but are marked `complete: false`
in regenerated rankings and excluded from full-benchmark ranking badges.

Only pathology models belong in the catalog and benchmark panels: pathology
pretraining, adaptation or fine-tuning is required. Architecture alone does not
determine eligibility (RetCCL and Ciga use ResNets trained on pathology). Each
reviewed catalog entry declares `domain: "pathology"`; importer mappings and every
result/ranking reference are checked against this catalog in CI. Generic vision
controls (including ImageNet ResNet50) are excluded everywhere. Official aggregate
scores retain their published definitions, even where upstream used a wider field;
Histoboard derives its own comparisons using only the retained pathology rows.

Benchmark result rows must come from the benchmark maintainers’ official
repository, including its exact model versions and task protocols. Model papers,
model cards and author-run evaluations cannot add rows, even if they use the same
benchmark. The retired `evaluations.json` store and UI have been removed.

The refresh manifest includes SHA-256-checked official snapshots for EVA, HEST,
PathoROB and THUNDER. `update_model_refresh.py` replaces whole panels and rankings,
so rows absent upstream are removed. It rejects arbitrary supplied scores and
non-allowlisted sources. CRoMa, PFM-DenseBench and Sepia have dedicated repository
importers. See `scraper/data/source_audit_2026_12_02.json` for the all-benchmark
audit, source fingerprints, counts and limitations.

Two explicitly labeled original-benchmark-publication sources are retained:
BC Survival Table 1 (paper provenance confirmed by the owner) and STAMP’s
published Source Data for Figure 2. These exceptions do not admit model papers.
Patho-Bench currently has no verified official repository results table; its
Atlas 2 model-paper scores and ranks have been removed. Keep that panel empty
until an official source can be verified.

Key model distinctions:

- OpenMidnight 1.0 and 1.1 remain separate checkpoints. Only the THUNDER models
  actually listed in the official 16-dataset panel receive those scores.
- OMNI’s released nine-teacher checkpoints differ from the paper variants.
  Neither the paper nor model cards supply benchmark table rows. The only OMNI
  rows are OMNI-L’s, from the official Sepia repository.
- RudolfV-2 appears in the official PathoROB and CRoMa repositories, but is absent
  from the current official EVA and HEST panels.
- Mettle 1 and 1.5 are separate releases. Both appear in CRoMa; only Mettle 1.5
  appears in PathoROB (official mean 0.931), THUNDER (official rank sum 49,
  added upstream on 2026-12-02) and Sepia. Neither appears in HEST or EVA.
  Sepia’s `mettle15` loads `slideflow-labs/mettle-1.5`; on 2026-12-16 it
  replaced `mettle` (Mettle 1, `slideflow-labs/mettle-1`), which Sepia no
  longer lists.
- Nemo-Open is the specialized, fine-tuned UNI2-h encoder extracted from its
  RF-DETR checkpoint, excluding detector heads. No benchmark scores are inferred:
  its only rows come from the official Sepia repository.
- New additions are tile encoders. Existing slide-model entries are preserved.

Sepia (`scraper/update_sepia_data.py`) reads the four files its leaderboard is
rendered from, in `docs/leaderboard/data/` of the official repository:
`models.json`, `datasets.json`, `results.json` (all three in Git LFS, hence the
`media.githubusercontent.com` URLs) and `test_intervals.csv`. Each of its 22
evaluation columns has its own primary metric, so Histoboard shows no average
score: per-column ranks are recomputed among the upstream roster (ties share the
average rank) and their unweighted mean must reproduce the published
`averageRank` of every model, which is stored in a virtual `sepia_aggregate` row.
The importer writes nothing if a column, a primary metric or a mean rank no
longer matches; an unmapped upstream model is reported and skipped. External
test sets carry `externalOf`. Sepia is maintained by Waiv, which also develops
Squall, the model ranked first on it.

The same importer writes a second, independent benchmark, `sepia_her2_robustness`,
from `her2_robustness.csv`: the HER2 cross-scanner robustness board (four equally
weighted metrics on TUM-HER2-TwoScans, the paired GT450/AT2 dataset of the
Schüffler Lab at the Technical University of Munich). Its two grading columns are the main
board’s TUM-HER2 GT450 and AT2 columns, which upstream counts in both rankings;
Histoboard stores them under both benchmarks. Component ranks, the mean rank and
the board order (rank sum, then the mean of the four values, then id) are
recomputed and must match the published ones. `rankings.json` keeps that board
order, so models tied on mean rank share a rank and stay in the official order;
the table sorts on the `displayRank` stored in the `sepia_her2_robustness_aggregate`
row. If either board fails its checks, neither is written.

Display metrics to at most four decimal places when sources expose more precision;
retain shorter published rounding (e.g. EVA, Sinai and BC Survival: three decimals).
Confidence intervals follow the same precision as scores. HEST uses four decimals.
THUNDER ECE uses decimal units (`0.XXX`), never a percentage. Rank precision follows
the upstream display where applicable (e.g. PFM-DenseBench: two decimals).

Run `python3 -m unittest discover -s scraper/tests -v` from the repository root
and `npm test` from `frontend` before building. CI runs both checks.

### Scaling plots and local design review

The shared `ScalingScatterPlot` connects each point to a model-name callout in
a dedicated column. Callouts are spaced vertically and the chart grows for larger
model selections, keeping names apart. A searchable list also lets users select
coincident points with mouse, touch or keyboard. Both plots show a linear OLS fit
and R² by default; size starts on a linear axis, with an optional log axis and a
fit in that coordinate system. Names and fits can be toggled. On narrow screens,
the labeled chart scrolls horizontally; hiding names restores the compact view.
CSV export uses the displayed data.

`scalingLaws.ts` requires complete task coverage for each selected benchmark, or
its official aggregate, and a known parameter count. THUNDER, CRoMa,
PFM-DenseBench and both Sepia boards use their official lower-is-better rank
aggregates. Each benchmark
is independently min–max normalized over its complete-coverage field, oriented
higher-is-better, then equally weighted. Constant benchmarks map to 0.5. Model
visibility filters do not alter the normalization field. Only verified benchmark results enter the plots.

For local review, run `npm run dev -- --hostname 127.0.0.1 --port 3000` in
`frontend` and open `http://127.0.0.1:3000`. The home, model and leaderboard pages
carry the design proposal, preserving Waiv violet `#7678b9` and coral `#FF5A60`.
The static production export retains its `/histoboard` base path.

## Weekly monitor and benchmark update agent

Every Sunday, `.github/workflows/scrape.yml`:

1. runs the live importers;
2. checks every monitored source for upstream changes;
3. runs the scraper tests;
4. opens a PR with any data change;
5. emails a summary (see ARCHITECTURE.md, Scraper System).

When the PR needs attention, it is opened as a draft and the benchmark update
agent (Claude Code, job `agent`) works on it. Its instructions are in
`.github/agent/benchmark-update.md`.

What the agent does depends on the benchmark:

- **Live importers** (PFM-DenseBench, CRoMa, Sepia): it fixes the issue, for
  example an unmapped or renamed model.
- **Reviewed snapshots** (EVA, HEST, PathoROB, THUNDER): it prepares the update,
  using `fetch_official_snapshot.py`, the `modelMap` and the refresh.
- **Fully manual benchmarks:** it only diagnoses.

It then comments on the PR and writes the top of the email. The PR stays a
draft: a person reviews it and marks it ready.

The agent edits files only. It gets a read-only GitHub token and a fixed
list of tools and websites. Before pushing its changes, the workflow runs
`scraper/src/verify_agent.py`, which rejects all of them if:

- a file outside the allowed paths changed;
- a snapshot differs from its official file;
- re-running the importers and the refresh changes the data, meaning it was
  edited by hand.

To run the agent again on an open draft PR, run the workflow manually with
`agent_pr` set to the PR's number. The `model` input chooses between `opus`
(the default) and `sonnet`. A manual run comments on the PR and sends no email.

The workflow pushes, opens PRs and comments as the `waiv-histoboard-bot`
GitHub App, owned by the organization and installed on this repository only
(Contents and Pull requests: read and write). Each job creates a token valid
for one hour from the App's key, so there is no token to renew. The key is the
`HISTOBOARD_BOT_PRIVATE_KEY` secret of the `histoboard-bot` environment, and
only runs on `main` can read it: a run started from another branch fails at
"Generate the App token". To test the workflow from a branch, ask a repository
admin to add the branch to the environment for the time of the test. The
App's client ID is the `HISTOBOARD_BOT_CLIENT_ID` repository variable.

The agent authenticates with the `CLAUDE_CODE_OAUTH_TOKEN` secret, a personal
Claude subscription token for now. Moving to an organization API key is
tracked in issue #142.
