#!/usr/bin/env python3
"""
Update Sepia data from the official GitHub repository.

Sepia (https://github.com/wearewaiv/sepia) evaluates frozen pathology
foundation models on immunohistochemistry (IHC). Its leaderboard page
(https://wearewaiv.github.io/sepia/leaderboard/) is rendered from four files
that `docs/leaderboard/build_data.py` writes from the per-run result files:

  docs/leaderboard/data/
  - models.json         → the roster and each model's official mean rank
  - datasets.json       → the 22 evaluation columns, their task family, column
                          order, and which ones are external test sets
  - results.json        → one primary-metric score per (model, column)
  - test_intervals.csv  → 95% bootstrap confidence intervals (2,000 replicates)

The three JSON files are stored in Git LFS, so they are fetched through
media.githubusercontent.com; the GitHub Pages deployment serves the same bytes
and is used as a fallback.

For each (model, column) pair this script writes one result with the score, its
confidence interval and the model's rank in that column. It also writes one
virtual `sepia_aggregate` row per model holding the official mean rank (the
same pattern CRoMa and PFM-DenseBench use).

Ranking follows the official board: every column ranks the models on its
primary metric (higher is better, ties share the average rank) and the board is
ordered by the unweighted mean of those ranks. The ranks are recomputed here
and must reproduce the published `averageRank` of every model, otherwise
nothing is written.

Not ingested:
  - the HER2 cross-scanner robustness sub-panel (`her2_robustness.csv`), which
    is a separate analysis and not part of the ranking;
  - the composite score and the per-task-family ranks (`rankings.json`), which
    Histoboard derives from the per-column ranks when the table is filtered;
  - the ~100 secondary metrics stored with each run.

Run from the repo root:
    python scraper/update_sepia_data.py
"""

import csv
import datetime
import io
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "frontend" / "src" / "data"
RESULTS_PATH = DATA_DIR / "results.json"
TASKS_PATH = DATA_DIR / "tasks.json"
RANKINGS_PATH = DATA_DIR / "rankings.json"

# ---------------------------------------------------------------------------
# Source URLs
# ---------------------------------------------------------------------------
DATA_PATH = "docs/leaderboard/data"
# Git LFS objects (the JSON files) resolve through the media host; the raw
# host would return the LFS pointer instead of the content.
LFS_BASE = f"https://media.githubusercontent.com/media/wearewaiv/sepia/main/{DATA_PATH}"
RAW_BASE = f"https://raw.githubusercontent.com/wearewaiv/sepia/main/{DATA_PATH}"
PAGES_BASE = "https://wearewaiv.github.io/sepia/leaderboard/data"

SOURCES = {
    "models.json": [f"{LFS_BASE}/models.json", f"{PAGES_BASE}/models.json"],
    "datasets.json": [f"{LFS_BASE}/datasets.json", f"{PAGES_BASE}/datasets.json"],
    "results.json": [f"{LFS_BASE}/results.json", f"{PAGES_BASE}/results.json"],
    "test_intervals.csv": [
        f"{RAW_BASE}/test_intervals.csv",
        f"{PAGES_BASE}/test_intervals.csv",
    ],
}

BENCHMARK_ID = "sepia"

# Virtual task holding the official mean rank. Deliberately absent from
# tasks.json so it never shows up as a column or inflates taskCount.
AGGREGATE_TASK_ID = "sepia_aggregate"

# ---------------------------------------------------------------------------
# Task families: upstream `taskType` → the name used in the Sepia paper
# ---------------------------------------------------------------------------
TASK_FAMILIES = {
    "Tile classification": "Tile classification",
    "Tile regression": "Tile regression",
    "Segmentation": "Semantic segmentation",
    "Instance segmentation": "Instance segmentation",
    "Point detection": "Cell detection",
    "WSI classification": "Slide classification",
    "WSI regression": "Slide regression",
}

# ---------------------------------------------------------------------------
# Evaluation columns, keyed by the upstream dataset id.
#
#   name          display name in the Sepia documentation
#   organ         Histoboard organ vocabulary ("multi-organ" when the column
#                 pools several sites)
#   marker        IHC marker(s) the column is stained for
#   metric        label of the primary metric, as the paper reports it
#   upstreamMetric  the `primaryMetricName` this label stands for; the import
#                 aborts if upstream switches a column to another metric
#
# The task family, the column order and the external-test-set links come from
# datasets.json. Update this dict whenever Sepia adds a column.
# ---------------------------------------------------------------------------
TASK_DEFS = {
    "deepliif_256_20X": {
        "id": "sepia_deepliif",
        "name": "DeepLIIF",
        "organ": "multi-organ",
        "marker": "Ki-67",
        "metric": "mPQ",
        "upstreamMetric": "mpq",
    },
    "deepliif_bc_256_20X": {
        "id": "sepia_deepliif_bc",
        "name": "DeepLIIF-BC",
        "organ": "breast",
        "marker": "Ki-67",
        "metric": "mPQ",
        "upstreamMetric": "mpq",
    },
    "lynsec_256_20X": {
        "id": "sepia_lynsec",
        "name": "LyNSeC",
        "organ": "lymph",
        "marker": "CD3, Ki-67, ERG",
        "metric": "mPQ",
        "upstreamMetric": "mpq",
    },
    "endonuke": {
        "id": "sepia_endonuke",
        "name": "EndoNuke",
        "organ": "endometrium",
        "marker": "ER, PR",
        "metric": "mF1",
        "upstreamMetric": "mf1",
    },
    "pan_tumor_tlymph": {
        "id": "sepia_pan_tumor_tlymph",
        "name": "Pan-Tumor T-Lymphocyte",
        "organ": "multi-organ",
        "marker": "CD3",
        "metric": "mF1",
        "upstreamMetric": "mf1",
    },
    "patherea": {
        "id": "sepia_patherea",
        "name": "Patherea",
        "organ": "multi-organ",
        "marker": "Ki-67",
        "metric": "mF1",
        "upstreamMetric": "mf1",
    },
    "rumc_nuclei": {
        "id": "sepia_rumc_nuclei",
        "name": "RUMC-Nuclei",
        "organ": "lung",
        "marker": "PD-L1",
        # Single class, so the macro F1 upstream stores is a plain F1.
        "metric": "F1",
        "upstreamMetric": "mf1",
    },
    "rumc_pdl1": {
        "id": "sepia_rumc_pdl1",
        "name": "RUMC-PDL1",
        "organ": "lung",
        "marker": "PD-L1",
        "metric": "mF1",
        "upstreamMetric": "mf1",
    },
    "cish": {
        "id": "sepia_cish",
        "name": "CISH",
        "organ": "colorectal",
        "marker": "13 markers",
        "metric": "dice",
        "upstreamMetric": "dice",
    },
    "ftu_256_mpp1_hpa": {
        "id": "sepia_ftu_hpa",
        "name": "FTU-HPA",
        "organ": "multi-organ",
        "marker": "DAB IHC (unspecified)",
        "metric": "dice",
        "upstreamMetric": "dice",
    },
    "precise_256_20X": {
        "id": "sepia_precise",
        "name": "PRECISE",
        "organ": "prostate",
        "marker": "HMWCK, AMACR",
        # Macro mean over the three foreground classes.
        "metric": "mDice",
        "upstreamMetric": "dice",
    },
    "her2_ihc_40x": {
        "id": "sepia_her2_ihc_40x",
        "name": "HER2-IHC-40x",
        "organ": "breast",
        "marker": "HER2",
        # Upstream `kappa` is quadratic-weighted (sepia/tasks/*classification.py).
        "metric": "qwk",
        "upstreamMetric": "kappa",
    },
    "mihic": {
        "id": "sepia_mihic",
        "name": "MIHIC",
        "organ": "lung",
        "marker": "12 markers",
        "metric": "balanced_accuracy",
        "upstreamMetric": "balanced_accuracy",
    },
    "lysto_256": {
        "id": "sepia_lysto",
        "name": "LYSTO",
        "organ": "multi-organ",
        "marker": "CD3, CD8",
        "metric": "qwk",
        "upstreamMetric": "qwk",
    },
    "adel": {
        "id": "sepia_adel",
        "name": "ADEL",
        "organ": "breast",
        "marker": "HER2",
        "metric": "qwk",
        "upstreamMetric": "kappa",
    },
    "her2match": {
        "id": "sepia_her2match",
        "name": "HER2match",
        "organ": "breast",
        "marker": "HER2",
        "metric": "qwk",
        "upstreamMetric": "kappa",
    },
    "her2_scanner_gt450": {
        "id": "sepia_tum_her2_gt450",
        "name": "TUM-HER2 GT450",
        "organ": "breast",
        "marker": "HER2",
        "metric": "qwk",
        "upstreamMetric": "kappa",
    },
    "her2_scanner_at2": {
        "id": "sepia_tum_her2_at2",
        "name": "TUM-HER2 AT2",
        "organ": "breast",
        "marker": "HER2",
        "metric": "qwk",
        "upstreamMetric": "kappa",
    },
    "hancock": {
        "id": "sepia_hancock",
        "name": "HANCOCK",
        "organ": "head-neck",
        "marker": "PD-L1",
        "metric": "auroc",
        "upstreamMetric": "auroc",
    },
    "impress_her2_pcr": {
        "id": "sepia_impress_pcr",
        "name": "IMPRESS-pCR",
        "organ": "breast",
        "marker": "PD-L1, CD163, CD8",
        "metric": "auroc",
        "upstreamMetric": "auroc",
    },
    "dlbcl_bcl2": {
        "id": "sepia_dlbcl_bcl2",
        "name": "DLBCL-BCL2",
        "organ": "lymph",
        "marker": "BCL2",
        "metric": "spearman",
        "upstreamMetric": "spearman",
    },
    "msk_lung_pdl1": {
        "id": "sepia_msk_lung_pdl1",
        "name": "MSK-Lung-PDL1",
        "organ": "lung",
        "marker": "PD-L1",
        "metric": "spearman",
        "upstreamMetric": "spearman",
    },
}

# ---------------------------------------------------------------------------
# Sepia model id → Histoboard model ID mapping
# Update this dict whenever Sepia adds an encoder to the board.
# ---------------------------------------------------------------------------
MODEL_KEY_MAP = {
    "squall": "waiv_squall",
    "rudolfv2": "aignostics_rudolfv_2",
    "uni": "mahmood_lab_uni",
    "uni2h": "mahmood_lab_uni2",
    "conch_v1_5": "mahmood_lab_conch_1_5",
    "virchow": "paige_ai_virchow",
    "virchow2": "paige_ai_virchow2",
    "gigapath": "microsoft_prov_gigapath",
    "hoptimus0": "bioptimus_h_optimus_0",
    "hoptimus1": "bioptimus_h_optimus_1",
    "h0_mini": "bioptimus_h0_mini",
    "midnight": "kaiko_ai_midnight_12k",
    "kaiko_vit_b8": "kaiko_ai_vit_b_8",
    "phikon_v2": "owkin_phikon_v2",
    "hibou_l": "hist_ai_hibou_l",
    "gpfm": "hkust_gpfm",
    "genbio_pathfm": "genbio_ai_genbio_pathfm",
    "stainnet_b": "hust_stainnet_base",
    "nemo_open": "octopath_nemo_open",
    "omni_l": "prism_omni_large",
    "pathryoshka_b": "tum_pathryoshka_b",
    # Sepia loads `slideflow-labs/Mettle`, which is the Mettle 1 checkpoint
    # (the repository redirects to `mettle-1`), not Mettle 1.5.
    "mettle": "slideflow_mettle_1",
}

# Encoders present upstream that are intentionally not ingested.
SKIPPED_MODELS: dict[str, str] = {}


class SourceError(Exception):
    """The upstream data no longer has the shape this importer was checked on."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def fetch_text(name: str) -> str:
    """Fetch a source file, trying each of its URLs in turn."""
    last_error: Exception | None = None
    for url in SOURCES[name]:
        print(f"  Fetching {url}")
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                text = response.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"    failed: {error}")
            last_error = error
            continue
        if text.startswith("version https://git-lfs.github.com/spec/"):
            print("    got a Git LFS pointer instead of the file")
            last_error = SourceError(f"{url} returned a Git LFS pointer")
            continue
        return text
    raise SourceError(f"could not fetch {name}: {last_error}")


def rounded(value: float | None, digits: int = 6) -> float | None:
    return None if value is None else round(value, digits)


def average_ranks(scores: dict[str, float]) -> dict[str, float]:
    """Rank higher-is-better scores; tied scores share the average rank."""
    ordered = sorted(scores, key=lambda key: scores[key], reverse=True)
    ranks: dict[str, float] = {}
    start = 0
    while start < len(ordered):
        end = start
        while end + 1 < len(ordered) and scores[ordered[end + 1]] == scores[ordered[start]]:
            end += 1
        shared = (start + 1 + end + 1) / 2
        for key in ordered[start : end + 1]:
            ranks[key] = shared
        start = end + 1
    return ranks


def as_rank(rank: float) -> int | float:
    """Store whole ranks as integers; only a shared rank keeps its fraction."""
    return int(rank) if float(rank).is_integer() else rank


def keep_unchanged_timestamps(entries: list[dict], previous: list[dict]) -> None:
    """Reuse the stored `retrievedAt` of entries whose data did not change.

    Re-stamping every entry on each run would rewrite results.json even when
    the source is untouched, so the weekly monitor would push a no-op branch.
    """
    def without_timestamp(entry: dict) -> dict:
        return {k: v for k, v in entry.items() if k != "retrievedAt"}

    by_key = {(e["modelId"], e["taskId"]): e for e in previous}
    for entry in entries:
        old = by_key.get((entry["modelId"], entry["taskId"]))
        if (
            old
            and "retrievedAt" in old
            and without_timestamp(old) == without_timestamp(entry)
        ):
            entry["retrievedAt"] = old["retrievedAt"]


def splice_in_place(results: list[dict], is_replaced, fresh: list[dict]) -> list[dict]:
    """Put `fresh` where the replaced block starts, not at the end of the file.

    Appending would move the whole block whenever another importer added rows
    after it, rewriting results.json for an unchanged source.
    """
    start = next((i for i, r in enumerate(results) if is_replaced(r)), len(results))
    return results[:start] + fresh + [r for r in results[start:] if not is_replaced(r)]


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def build(
    models: list[dict],
    datasets: list[dict],
    results: list[dict],
    intervals: list[dict],
    retrieved_at: str,
) -> tuple[list[dict], list[dict], list[dict], list[str]]:
    """Turn the upstream files into (tasks, entries, aggregate rows, notes).

    Raises SourceError when the upstream data cannot be imported faithfully.
    """
    notes: list[str] = []

    # -- Columns -----------------------------------------------------------
    unknown = sorted(d["id"] for d in datasets if d["id"] not in TASK_DEFS)
    if unknown:
        raise SourceError(f"unknown evaluation column(s) {unknown}: add them to TASK_DEFS")
    missing = sorted(set(TASK_DEFS) - {d["id"] for d in datasets})
    if missing:
        raise SourceError(f"column(s) {missing} are no longer published upstream")

    columns = sorted(datasets, key=lambda d: d["groupOrder"])
    tasks: list[dict] = []
    for column in columns:
        family = TASK_FAMILIES.get(column["taskType"])
        if family is None:
            raise SourceError(
                f"unknown task type {column['taskType']!r} for {column['id']}: "
                "add it to TASK_FAMILIES"
            )
        if column.get("primaryMetricMode") != "max":
            raise SourceError(
                f"{column['id']} is no longer higher-is-better "
                f"(primaryMetricMode={column.get('primaryMetricMode')!r})"
            )
        definition = TASK_DEFS[column["id"]]
        task = {
            "id": definition["id"],
            "benchmarkId": BENCHMARK_ID,
            "name": definition["name"],
            "category": family,
            "organ": definition["organ"],
            "metric": definition["metric"],
            "marker": definition["marker"],
        }
        if column.get("isExternal"):
            source_dataset = column.get("sourceDataset")
            if source_dataset not in TASK_DEFS:
                raise SourceError(
                    f"{column['id']} is an external test set of unknown column "
                    f"{source_dataset!r}"
                )
            task["externalOf"] = TASK_DEFS[source_dataset]["id"]
        tasks.append(task)

    # -- Scores ------------------------------------------------------------
    upstream_ids = [m["id"] for m in models]
    scores: dict[str, dict[str, dict]] = {d["id"]: {} for d in datasets}
    for row in results:
        dataset_id, model_id = row["datasetId"], row["modelId"]
        if dataset_id not in scores:
            raise SourceError(f"result for unknown column {dataset_id!r}")
        if model_id not in upstream_ids:
            raise SourceError(f"result for unknown model {model_id!r}")
        if model_id in scores[dataset_id]:
            raise SourceError(f"duplicate result for ({model_id}, {dataset_id})")
        expected = TASK_DEFS[dataset_id]["upstreamMetric"]
        if row["primaryMetricName"] != expected:
            raise SourceError(
                f"{dataset_id} now reports {row['primaryMetricName']!r} "
                f"instead of {expected!r}: review TASK_DEFS"
            )
        if not isinstance(row["value"], (int, float)):
            raise SourceError(f"non-numeric score for ({model_id}, {dataset_id})")
        scores[dataset_id][model_id] = row

    # -- Ranks: among the models scored on every column, as upstream does ---
    complete = [
        m for m in upstream_ids if all(m in scores[d["id"]] for d in datasets)
    ]
    incomplete = [m for m in upstream_ids if m not in complete]
    for model_id in incomplete:
        notes.append(f"{model_id} is not scored on every column and is left unranked")

    column_ranks = {
        d["id"]: average_ranks({m: scores[d["id"]][m]["value"] for m in complete})
        for d in datasets
    }
    official_rank = {m["id"]: m.get("averageRank") for m in models}
    for model_id in complete:
        mean = sum(column_ranks[d["id"]][model_id] for d in datasets) / len(datasets)
        published = official_rank[model_id]
        # Published to two decimals, hence the half-unit tolerance.
        if published is None or abs(mean - published) > 0.005 + 1e-9:
            raise SourceError(
                f"recomputed mean rank of {model_id} ({mean:.4f}) does not "
                f"reproduce the published averageRank ({published})"
            )

    # -- Confidence intervals ---------------------------------------------
    # Upstream shows an interval only when it was computed on the very run
    # whose score is displayed; the same guard applies here.
    interval_by_key = {(row["dataset"], row["model"]): row for row in intervals}

    def interval_for(row: dict) -> tuple[float, float] | None:
        found = interval_by_key.get((row["datasetId"], row["modelId"]))
        if found is None:
            return None
        if (
            found["metric"] != row["primaryMetricName"]
            or float(found["score"]) != float(row["value"])
            or found["run_timestamp"] != row["runTimestamp"]
        ):
            return None
        return float(found["low"]), float(found["high"])

    # -- Entries -----------------------------------------------------------
    entries: list[dict] = []
    aggregate_entries: list[dict] = []
    without_interval = 0
    for model_id in upstream_ids:
        hid = MODEL_KEY_MAP.get(model_id)
        if hid is None:
            reason = SKIPPED_MODELS.get(model_id, "not mapped: add it to MODEL_KEY_MAP")
            notes.append(f"skipping {model_id} ({reason})")
            continue

        for column in columns:
            row = scores[column["id"]].get(model_id)
            if row is None:
                continue
            entry = {
                "modelId": hid,
                "taskId": TASK_DEFS[column["id"]]["id"],
                "value": rounded(row["value"]),
                # Rank among the upstream roster, so a skipped model leaves a
                # gap instead of shifting everyone below it.
                "rank": as_rank(column_ranks[column["id"]].get(model_id, 0)),
                "source": BENCHMARK_ID,
                "retrievedAt": retrieved_at,
            }
            interval = interval_for(row)
            if interval is None:
                without_interval += 1
            else:
                entry["ciLower"] = rounded(interval[0])
                entry["ciUpper"] = rounded(interval[1])
            entries.append(entry)

        if model_id in complete:
            aggregate_entries.append(
                {
                    "modelId": hid,
                    "taskId": AGGREGATE_TASK_ID,
                    "value": official_rank[model_id],
                    "source": BENCHMARK_ID,
                }
            )

    if without_interval:
        notes.append(f"{without_interval} score(s) have no matching confidence interval")

    return tasks, entries, aggregate_entries, notes


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    print("Updating Sepia data...")

    try:
        models = json.loads(fetch_text("models.json"))
        datasets = json.loads(fetch_text("datasets.json"))
        results = json.loads(fetch_text("results.json"))
        intervals = list(csv.DictReader(io.StringIO(fetch_text("test_intervals.csv"))))

        retrieved_at = (
            datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        )
        tasks, entries, aggregate_entries, notes = build(
            models, datasets, results, intervals, retrieved_at
        )
    except (SourceError, KeyError, ValueError) as error:
        # Never write a partial panel: the stored data stays as it is and the
        # failing step surfaces the change.
        print(f"  ERROR: {error!r}", file=sys.stderr)
        print("  Nothing was written.", file=sys.stderr)
        return 1

    for note in notes:
        print(f"  Note: {note}")
    print(
        f"  Built {len(entries)} per-column entries and "
        f"{len(aggregate_entries)} mean-rank rows across {len(tasks)} columns"
    )

    # -- tasks.json ----------------------------------------------------------
    with open(TASKS_PATH) as f:
        stored_tasks: list[dict] = json.load(f)
    tasks_out = splice_in_place(
        stored_tasks, lambda t: t.get("benchmarkId") == BENCHMARK_ID, tasks
    )
    with open(TASKS_PATH, "w") as f:
        json.dump(tasks_out, f, indent=2, ensure_ascii=False)
    print(f"  Wrote {len(tasks)} tasks to tasks.json")

    # -- results.json --------------------------------------------------------
    with open(RESULTS_PATH) as f:
        stored_results: list[dict] = json.load(f)
    keep_unchanged_timestamps(
        entries, [r for r in stored_results if r.get("source") == BENCHMARK_ID]
    )
    results_out = splice_in_place(
        stored_results,
        lambda r: r.get("source") == BENCHMARK_ID,
        entries + aggregate_entries,
    )
    with open(RESULTS_PATH, "w") as f:
        json.dump(results_out, f, indent=2, ensure_ascii=False)
    print(f"  Wrote {len(entries) + len(aggregate_entries)} entries to results.json")

    # -- rankings.json -------------------------------------------------------
    # `avgScore` carries the official mean rank so the shared ranking helper
    # (scoreHigherIsBetter: false for "sepia") reproduces the published order.
    with open(RANKINGS_PATH) as f:
        rankings: dict = json.load(f)
    column_count: dict[str, int] = {}
    for entry in entries:
        column_count[entry["modelId"]] = column_count.get(entry["modelId"], 0) + 1
    rankings[BENCHMARK_ID] = {
        e["modelId"]: {
            "avgRank": round(e["value"], 2),
            "taskCount": column_count[e["modelId"]],
            "avgScore": round(e["value"], 2),
        }
        for e in sorted(aggregate_entries, key=lambda e: e["modelId"])
    }
    with open(RANKINGS_PATH, "w") as f:
        json.dump(rankings, f, indent=2, ensure_ascii=False)
    print(f"  Wrote {len(rankings[BENCHMARK_ID])} rankings to rankings.json")

    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
