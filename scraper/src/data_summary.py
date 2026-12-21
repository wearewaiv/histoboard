"""
What the weekly run changed in Histoboard's own data, per benchmark: models
added or removed, how many scores changed, and the top 3 before and after.

Compares frontend/src/data/{results,rankings}.json at a git revision (the
checked-out main, before the run commits) with the files on disk.
Standard library only.
"""

import json
import subprocess
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "frontend" / "src" / "data"
TOP = 3


def _benchmark_of(row: dict, task_benchmark: dict[str, str]) -> str:
    return row.get("source") or task_benchmark.get(row["taskId"], "unknown")


def _is_aggregate(row: dict, task_benchmark: dict[str, str]) -> bool:
    # Mean-rank / rank-sum rows are virtual tasks, absent from tasks.json.
    return row["taskId"] not in task_benchmark


def _top(rankings: dict, benchmark: str) -> list[str]:
    board = rankings.get(benchmark) or {}
    ranked = [(entry.get("avgRank"), model) for model, entry in board.items()]
    ranked = sorted((rank, model) for rank, model in ranked if rank is not None)
    return [model for _, model in ranked[:TOP]]


def summarize(
    old_results: list[dict],
    new_results: list[dict],
    old_rankings: dict,
    new_rankings: dict,
    tasks: list[dict],
    model_names: Optional[dict[str, str]] = None,
    benchmark_names: Optional[dict[str, str]] = None,
) -> list[dict]:
    """Per changed benchmark: {"id", "name", "added", "removed",
    "scores_changed", "top_before", "top_after"}. Model ids are shown by name."""
    model_names = model_names or {}
    benchmark_names = benchmark_names or {}
    task_benchmark = {t["id"]: t["benchmarkId"] for t in tasks}

    def index(rows):
        by_benchmark: dict[str, dict] = {}
        for row in rows:
            key = (row["modelId"], row["taskId"])
            by_benchmark.setdefault(_benchmark_of(row, task_benchmark), {})[key] = row
        return by_benchmark

    old, new = index(old_results), index(new_results)

    def name(model: str) -> str:
        return model_names.get(model, model)

    summary = []
    for benchmark in sorted(set(old) | set(new) | set(old_rankings) | set(new_rankings)):
        before, after = old.get(benchmark, {}), new.get(benchmark, {})
        if before == after and old_rankings.get(benchmark) == new_rankings.get(benchmark):
            continue
        models_before = {model for model, _ in before}
        models_after = {model for model, _ in after}
        scores_changed = sum(
            1
            for key, row in after.items()
            if key in before
            and not _is_aggregate(row, task_benchmark)
            and row.get("value") != before[key].get("value")
        )
        top_before, top_after = _top(old_rankings, benchmark), _top(new_rankings, benchmark)
        summary.append(
            {
                "id": benchmark,
                "name": benchmark_names.get(benchmark, benchmark),
                "added": sorted(name(m) for m in models_after - models_before),
                "removed": sorted(name(m) for m in models_before - models_after),
                "scores_changed": scores_changed,
                "top_before": [name(m) for m in top_before],
                "top_after": [name(m) for m in top_after],
            }
        )
    return summary


def _git_json(revision: str, path: Path):
    relative = path.relative_to(ROOT).as_posix()
    shown = subprocess.run(
        ["git", "show", f"{revision}:{relative}"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    return json.loads(shown.stdout)


def summarize_worktree(revision: str = "HEAD") -> list[dict]:
    """Summarize the data files on disk against `revision`."""

    def read(name: str):
        return json.loads((DATA / f"{name}.json").read_text())

    models = {m["id"]: m["name"] for m in read("models")}
    benchmarks = {b["id"]: b["name"] for b in read("benchmarks")}
    return summarize(
        _git_json(revision, DATA / "results.json"),
        read("results"),
        _git_json(revision, DATA / "rankings.json"),
        read("rankings"),
        read("tasks"),
        models,
        benchmarks,
    )
