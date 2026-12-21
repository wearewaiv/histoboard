"""
Run the live importers for the weekly monitor, recording failures instead of
stopping the run.

A failing importer writes nothing (each one validates before writing). Its
failure is recorded in the import report, so the weekly PR is opened as a
draft that needs attention, and the email says what failed. Until that PR is
merged, the stored source hashes on main stay unchanged, so the next run flags
the change again.

Usage (from the repository root):
    python scraper/src/run_importers.py
"""

import subprocess
import sys
from pathlib import Path

SCRAPER_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRAPER_DIR))

from src import import_report  # noqa: E402

#: Importer script → the benchmarks it writes.
IMPORTERS = {
    "update_pfm_densebench_data.py": ["pfm_densebench"],
    "update_croma_data.py": ["croma"],
    "update_sepia_data.py": ["sepia", "sepia_her2_robustness"],
}

#: Lines of importer output kept in the report when it fails.
ERROR_TAIL_LINES = 5


def main() -> int:
    import_report.reset()
    for script in IMPORTERS:
        print(f"::group::{script}", flush=True)
        completed = subprocess.run(
            [sys.executable, str(SCRAPER_DIR / script)],
            capture_output=True,
            text=True,
        )
        print(completed.stdout, end="")
        print(completed.stderr, end="", file=sys.stderr)
        print("::endgroup::", flush=True)
        if completed.returncode != 0:
            output = (completed.stderr or completed.stdout).strip().splitlines()
            detail = "\n".join(output[-ERROR_TAIL_LINES:]) or f"exit code {completed.returncode}"
            import_report.record_failure(script, detail)
            print(f"::warning title=Importer failed::{script} failed and wrote nothing")
    # Failures are reported, not raised: the run continues to the monitor.
    return 0


if __name__ == "__main__":
    sys.exit(main())
