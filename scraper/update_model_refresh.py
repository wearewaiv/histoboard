#!/usr/bin/env python3
"""Apply the reviewed December 2026 model refresh without network access.

Source transcriptions, fingerprints and protocol decisions live in
data/model_refresh_2026_12.json. Re-running is deterministic. CRoMa is refreshed
separately by update_croma_data.py, which preserves the upstream selection flag.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path(__file__).parent / "data/model_refresh_2026_12.json"


def read(path: Path):
    return json.loads(path.read_text())


def write(path: Path, value) -> None:
    # Match the existing JSON formatting (including no trailing newline).
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False))


def apply_refresh(data_dir: Path, manifest: dict) -> None:
    models = {model["id"]: model for model in read(data_dir / "models.json")}
    models.update({model["id"]: model for model in manifest["models"]})
    tasks = {task["id"]: task for task in read(data_dir / "tasks.json")}
    results = read(data_dir / "results.json")
    updates = {(r["modelId"], r["taskId"]): r for r in manifest["results"]}
    assert len(updates) == len(manifest["results"]), "Duplicate refresh results"
    for (model_id, task_id), entry in updates.items():
        assert model_id in models, model_id
        assert task_id == "thunder_ranksum" or task_id in tasks, task_id
        if task_id in tasks:
            assert tasks[task_id]["benchmarkId"] == entry["source"], entry
            assert 0 <= entry["value"] <= 1, entry
        assert entry["sourceUrl"] and entry["protocol"], entry

    # Replace in place to keep diffs readable, then append genuinely new rows.
    seen = set()
    for index, result in enumerate(results):
        key = (result["modelId"], result["taskId"])
        if key in updates:
            results[index] = updates[key]
            seen.add(key)
    results.extend(value for key, value in updates.items() if key not in seen)

    rankings = read(data_dir / "rankings.json")
    for benchmark in {r["source"] for r in manifest["results"]} - {"thunder"}:
        by_task = defaultdict(list)
        for result in results:
            if result["source"] == benchmark and result["taskId"] in tasks:
                by_task[result["taskId"]].append(result)
        by_model = defaultdict(list)
        for task_results in by_task.values():
            ordered = sorted(task_results, key=lambda r: r["value"], reverse=True)
            last_value, last_rank = None, 0
            for index, result in enumerate(ordered, 1):
                if result["value"] != last_value:
                    last_rank = index
                result["rank"] = last_rank
                last_value = result["value"]
                by_model[result["modelId"]].append(result)
        rankings[benchmark] = {
            mid: {
                "avgRank": round(mean(r["rank"] for r in rows), 4),
                "taskCount": len(rows),
                "complete": len(rows) == sum(t["benchmarkId"] == benchmark for t in tasks.values()),
                "avgScore": round(mean(r["value"] for r in rows), 4),
            }
            for mid, rows in sorted(by_model.items())
        }
    # Keep official THUNDER rank sums, including its natural-image reference field.
    # Do not mistakenly rank the rank-sum virtual row as a seventh task.
    rankings["thunder"] = manifest["thunderRankings"]
    write(data_dir / "models.json", list(models.values()))
    write(data_dir / "results.json", results)
    write(data_dir / "rankings.json", rankings)
    write(data_dir / "evaluations.json", manifest["evaluations"])


if __name__ == "__main__":
    apply_refresh(ROOT / "frontend/src/data", read(MANIFEST))
    print("Applied model refresh and recomputed affected rankings.")
