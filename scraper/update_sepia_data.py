#!/usr/bin/env python3
"""
Update Sepia data from the official GitHub repository.

Sepia (https://github.com/wearewaiv/sepia) evaluates frozen pathology
foundation models on immunohistochemistry (IHC). Its leaderboard page
(https://wearewaiv.github.io/sepia/leaderboard/) holds two independent boards,
imported here as two Histoboard benchmarks.

1. The main board ("sepia") is rendered from four files that
`docs/leaderboard/build_data.py` writes from the per-run result files:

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

2. The HER2 cross-scanner robustness board ("sepia_her2_robustness") is one
file, written by `docs/leaderboard/build_her2_robustness.py`:

  - her2_robustness.csv → four metrics per model on TUM-HER2-TwoScans, the
                          Schüffler Lab's (Technical University of Munich)
                          paired dataset of 200 HER2 slides scanned on a Leica
                          Aperio GT450 and an AT2; their ranks, the mean rank
                          and the board order

Its four metrics are equally weighted: HER2 grading QWK against the reference
grade on each scanner, QWK agreement between the predictions on the two scans,
and own-slide tile retrieval Recall@1. The grading columns are the main board's
TUM-HER2 GT450 and AT2 columns; upstream counts them in both rankings. The
component ranks, the mean rank and the board order (rank sum, then mean raw
value, then id) are recomputed and must match the published ones.

Not ingested:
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
    "her2_robustness.csv": [
        f"{RAW_BASE}/her2_robustness.csv",
        f"{PAGES_BASE}/her2_robustness.csv",
    ],
}

BENCHMARK_ID = "sepia"

# Virtual task holding the official mean rank. Deliberately absent from
# tasks.json so it never shows up as a column or inflates taskCount.
AGGREGATE_TASK_ID = "sepia_aggregate"

# The HER2 cross-scanner robustness board is a benchmark of its own.
ROBUSTNESS_BENCHMARK_ID = "sepia_her2_robustness"
ROBUSTNESS_AGGREGATE_TASK_ID = "sepia_her2_robustness_aggregate"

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
    # Sepia's `mettle15` loads `slideflow-labs/mettle-1.5` (its
    # leaderboard/models/mettle15/model.py), the Mettle 1.5 checkpoint. It
    # replaced `mettle` (Mettle 1, `slideflow-labs/mettle-1`) on the board on
    # 2026-12-16 (wearewaiv/sepia@934eb2f); Mettle 1 is no longer listed.
    "mettle15": "slideflow_mettle_1_5",
}

# Encoders present upstream that are intentionally not ingested.
SKIPPED_MODELS: dict[str, str] = {}

# ---------------------------------------------------------------------------
# HER2 cross-scanner robustness: the four equally weighted metrics, keyed by
# their column in her2_robustness.csv and listed in the board's column order.
# All are higher-is-better. `interval` tells whether upstream publishes a
# confidence interval (`<column>_low` / `<column>_high`).
# ---------------------------------------------------------------------------
ROBUSTNESS_TASK_DEFS = {
    "gt450_qwk": {
        "id": "sepia_her2_robustness_gt450",
        "name": "TUM-HER2 GT450",
        "category": "HER2 grading",
        "metric": "qwk",
        "interval": True,
    },
    "at2_qwk": {
        "id": "sepia_her2_robustness_at2",
        "name": "TUM-HER2 AT2",
        "category": "HER2 grading",
        "metric": "qwk",
        "interval": True,
    },
    "agreement_qwk": {
        "id": "sepia_her2_robustness_agreement",
        "name": "Cross-scanner agreement",
        "category": "Prediction agreement",
        "metric": "qwk",
        "interval": True,
    },
    "global_r1": {
        "id": "sepia_her2_robustness_retrieval",
        "name": "Own-slide retrieval",
        "category": "Tile retrieval",
        "metric": "recall@1",
        "interval": False,
    },
}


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


def report_unmapped(benchmark_id: str, models) -> None:
    """Record upstream models skipped as unmapped for the weekly report.

    Imported here, not at the top, so tests can load this module by path:
    `src` is importable when the script runs, as scraper/ is then on sys.path.
    """
    from src import import_report

    import_report.record_unmapped(benchmark_id, models)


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


def build_robustness(
    rows: list[dict], retrieved_at: str
) -> tuple[list[dict], list[dict], list[dict], list[str]]:
    """Turn her2_robustness.csv into (tasks, entries, aggregate rows, notes).

    The aggregate rows come back in the board's order. Raises SourceError when
    the published ranks or order cannot be reproduced from the values.
    """
    notes: list[str] = []
    if not rows:
        raise SourceError("her2_robustness.csv has no rows")

    components = list(ROBUSTNESS_TASK_DEFS)
    published = {
        column[: -len("_rank")]
        for column in rows[0]
        if column.endswith("_rank") and column not in ("mean_rank", "display_rank")
    }
    if published != set(components):
        raise SourceError(
            f"robustness metrics changed upstream: {sorted(published)} instead of "
            f"{sorted(components)}: review ROBUSTNESS_TASK_DEFS"
        )

    by_model = {row["model_id"]: row for row in rows}
    if len(by_model) != len(rows):
        raise SourceError("duplicate model in her2_robustness.csv")
    values = {
        model_id: {c: float(row[c]) for c in components}
        for model_id, row in by_model.items()
    }

    # -- Ranks, mean rank and order, as upstream computes them --------------
    ranks = {
        c: average_ranks({model_id: values[model_id][c] for model_id in values})
        for c in components
    }
    rank_sum = {m: sum(ranks[c][m] for c in components) for m in values}
    mean_raw = {
        m: round(sum(values[m].values()) / len(components), 4) for m in values
    }
    for model_id, row in by_model.items():
        for c in components:
            if float(row[f"{c}_rank"]) != ranks[c][model_id]:
                raise SourceError(
                    f"recomputed {c} rank of {model_id} ({ranks[c][model_id]}) "
                    f"differs from the published one ({row[f'{c}_rank']})"
                )
        if abs(float(row["mean_rank"]) - rank_sum[model_id] / len(components)) > 1e-9:
            raise SourceError(
                f"recomputed robustness mean rank of {model_id} "
                f"({rank_sum[model_id] / len(components)}) differs from the "
                f"published one ({row['mean_rank']})"
            )
    order = sorted(values, key=lambda m: (rank_sum[m], -mean_raw[m], m))
    published_order = sorted(by_model, key=lambda m: int(by_model[m]["display_rank"]))
    if order != published_order:
        raise SourceError("recomputed robustness board order differs from display_rank")

    # -- Tasks ---------------------------------------------------------------
    tasks = [
        {
            "id": definition["id"],
            "benchmarkId": ROBUSTNESS_BENCHMARK_ID,
            "name": definition["name"],
            "category": definition["category"],
            "organ": "breast",
            "metric": definition["metric"],
            "marker": "HER2",
        }
        for definition in ROBUSTNESS_TASK_DEFS.values()
    ]

    # -- Entries, in board order --------------------------------------------
    entries: list[dict] = []
    aggregate_entries: list[dict] = []
    for model_id in order:
        hid = MODEL_KEY_MAP.get(model_id)
        if hid is None:
            reason = SKIPPED_MODELS.get(model_id, "not mapped: add it to MODEL_KEY_MAP")
            notes.append(f"skipping {model_id} on the robustness board ({reason})")
            continue
        row = by_model[model_id]
        for c, definition in ROBUSTNESS_TASK_DEFS.items():
            entry = {
                "modelId": hid,
                "taskId": definition["id"],
                "value": rounded(values[model_id][c]),
                "rank": as_rank(ranks[c][model_id]),
                "source": ROBUSTNESS_BENCHMARK_ID,
                "retrievedAt": retrieved_at,
            }
            if definition["interval"]:
                entry["ciLower"] = rounded(float(row[f"{c}_low"]))
                entry["ciUpper"] = rounded(float(row[f"{c}_high"]))
            entries.append(entry)
        aggregate_entries.append(
            {
                "modelId": hid,
                "taskId": ROBUSTNESS_AGGREGATE_TASK_ID,
                "value": float(row["mean_rank"]),
                "source": ROBUSTNESS_BENCHMARK_ID,
                # Position on the official board: ties in mean rank are broken
                # by the mean of the four raw values.
                "displayRank": int(row["display_rank"]),
            }
        )

    return tasks, entries, aggregate_entries, notes


def grading_mismatches(results: list[dict], robustness_rows: list[dict]) -> list[str]:
    """Models whose GT450 / AT2 QWK differs between the two upstream files.

    The robustness board reuses the main board's two TUM-HER2 columns, so the
    files should agree. A difference is reported, not fatal: each board is
    imported from its own file.
    """
    shared = {"gt450_qwk": "her2_scanner_gt450", "at2_qwk": "her2_scanner_at2"}
    main = {(r["modelId"], r["datasetId"]): r["value"] for r in results}
    return sorted(
        {
            row["model_id"]
            for row in robustness_rows
            for column, dataset_id in shared.items()
            if (row["model_id"], dataset_id) in main
            and abs(float(row[column]) - float(main[(row["model_id"], dataset_id)])) > 1e-9
        }
    )


def merge_benchmark(
    benchmark_id: str,
    stored: dict[str, list | dict],
    tasks: list[dict],
    entries: list[dict],
    aggregate_entries: list[dict],
    ranking_order: list[dict] | None = None,
) -> None:
    """Replace one benchmark's tasks, results and rankings in the loaded data.

    `ranking_order` lists the mean-rank rows in the order rankings.json should
    keep them (default: as given).
    """
    stored["tasks"] = splice_in_place(
        stored["tasks"], lambda t: t.get("benchmarkId") == benchmark_id, tasks
    )
    keep_unchanged_timestamps(
        entries, [r for r in stored["results"] if r.get("source") == benchmark_id]
    )
    stored["results"] = splice_in_place(
        stored["results"],
        lambda r: r.get("source") == benchmark_id,
        entries + aggregate_entries,
    )
    # `avgScore` carries the official mean rank so the shared ranking helper
    # (scoreHigherIsBetter: false for both boards) reproduces the published
    # order. The helper keeps insertion order among equal mean ranks.
    task_count: dict[str, int] = {}
    for entry in entries:
        task_count[entry["modelId"]] = task_count.get(entry["modelId"], 0) + 1
    stored["rankings"][benchmark_id] = {
        e["modelId"]: {
            "avgRank": round(e["value"], 2),
            "taskCount": task_count[e["modelId"]],
            "avgScore": round(e["value"], 2),
        }
        for e in (ranking_order or aggregate_entries)
    }
    print(
        f"  {benchmark_id}: {len(tasks)} tasks, {len(entries)} scores, "
        f"{len(aggregate_entries)} mean-rank rows"
    )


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
        robustness_rows = list(
            csv.DictReader(io.StringIO(fetch_text("her2_robustness.csv")))
        )

        retrieved_at = (
            datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        )
        tasks, entries, aggregate_entries, notes = build(
            models, datasets, results, intervals, retrieved_at
        )
        rob_tasks, rob_entries, rob_aggregate, rob_notes = build_robustness(
            robustness_rows, retrieved_at
        )
        notes += rob_notes
        mismatched = grading_mismatches(results, robustness_rows)
        if mismatched:
            notes.append(
                "GT450 / AT2 QWK differs between results.json and "
                f"her2_robustness.csv for {mismatched}"
            )
    except (SourceError, KeyError, ValueError) as error:
        # Never write a partial panel: the stored data stays as it is and the
        # failing step surfaces the change.
        print(f"  ERROR: {error!r}", file=sys.stderr)
        print("  Nothing was written.", file=sys.stderr)
        return 1

    for note in notes:
        print(f"  Note: {note}")

    def unknown(model_id: str) -> bool:
        return model_id not in MODEL_KEY_MAP and model_id not in SKIPPED_MODELS

    report_unmapped(BENCHMARK_ID, [m["id"] for m in models if unknown(m["id"])])
    report_unmapped(
        ROBUSTNESS_BENCHMARK_ID,
        [row["model_id"] for row in robustness_rows if unknown(row["model_id"])],
    )

    paths = {"tasks": TASKS_PATH, "results": RESULTS_PATH, "rankings": RANKINGS_PATH}
    stored: dict[str, list | dict] = {}
    for name, path in paths.items():
        with open(path) as f:
            stored[name] = json.load(f)

    merge_benchmark(
        BENCHMARK_ID,
        stored,
        tasks,
        entries,
        aggregate_entries,
        ranking_order=sorted(aggregate_entries, key=lambda e: e["modelId"]),
    )
    # The robustness rows are already in board order, which rankings.json keeps
    # so that models tied on mean rank stay in the official order.
    merge_benchmark(
        ROBUSTNESS_BENCHMARK_ID, stored, rob_tasks, rob_entries, rob_aggregate
    )

    for name, path in paths.items():
        with open(path, "w") as f:
            json.dump(stored[name], f, indent=2, ensure_ascii=False)

    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
