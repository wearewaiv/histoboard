"""
Per-run record of what the importers could not handle on their own.

Each importer adds the upstream models it skipped because they are not in its
MODEL_KEY_MAP (models listed in its SKIPPED_MODELS are left out on purpose and
are not recorded). `run_importers` adds the importers that failed. The weekly
report reads the file to flag the run as needing attention.

The file lives in data/reports/, which is gitignored: it only describes the
current run. Standard library only, so importers and tests can use it without
the monitor's dependencies.
"""

import json
from pathlib import Path

REPORT_FILE = Path(__file__).resolve().parent.parent / "data" / "reports" / "import_report.json"


def load(path: Path = REPORT_FILE) -> dict:
    """Return the report: {"unmapped": {benchmark: [model, ...]}, "failed": {importer: detail}}."""
    if path.exists():
        report = json.loads(path.read_text())
    else:
        report = {}
    report.setdefault("unmapped", {})
    report.setdefault("failed", {})
    return report


def _save(report: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False))


def reset(path: Path = REPORT_FILE) -> None:
    """Start an empty report for a new run."""
    _save({"unmapped": {}, "failed": {}}, path)


def record_unmapped(benchmark: str, models, path: Path = REPORT_FILE) -> None:
    """Record upstream models of `benchmark` that the importer skipped as unmapped."""
    models = sorted(set(models))
    if not models:
        return
    report = load(path)
    known = set(report["unmapped"].get(benchmark, []))
    report["unmapped"][benchmark] = sorted(known | set(models))
    _save(report, path)


def record_failure(importer: str, detail: str, path: Path = REPORT_FILE) -> None:
    """Record an importer that failed (it wrote nothing)."""
    report = load(path)
    report["failed"][importer] = detail
    _save(report, path)
