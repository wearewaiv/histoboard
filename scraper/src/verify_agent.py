"""
Checks the workflow runs on the benchmark update agent's changes before
pushing them. The agent's edits are rejected, and nothing is pushed, if:

1. it changed a file outside the paths it may change;
2. an official snapshot differs from the file at its official URL, or from
   the SHA-256 recorded in the refresh manifest (scores must come from the
   official file, byte for byte);
3. re-running the importers and the refresh script changes the data files:
   then some data was edited by hand instead of produced by the scripts.

Usage (from the repository root, after the agent ran):
    python3 scraper/src/verify_agent.py --base <commit before the agent>

Prints one problem per line and exits 1 if there is any.
"""

import argparse
import hashlib
import importlib.util
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRAPER = ROOT / "scraper"

#: What the agent may change. Directories end with "/".
ALLOWED = (
    "CHANGELOG.md",
    "DEVELOPER_GUIDE.md",
    "frontend/src/app/news/page.tsx",
    "frontend/src/data/models.json",
    "frontend/src/data/rankings.json",
    "frontend/src/data/results.json",
    "frontend/src/data/tasks.json",
    "scraper/data/model_refresh_2026_12.json",
    "scraper/data/official/",
    "scraper/tests/",
    "scraper/update_croma_data.py",
    "scraper/update_model_refresh.py",
    "scraper/update_pfm_densebench_data.py",
    "scraper/update_sepia_data.py",
)

#: Files the scripts produce; they must be reproducible.
GENERATED = (
    "frontend/src/data/models.json",
    "frontend/src/data/rankings.json",
    "frontend/src/data/results.json",
    "frontend/src/data/tasks.json",
)


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout


def changed_paths(base: str) -> list[str]:
    """Files changed since `base`, committed or not, including new files."""
    tracked = _git("diff", "--name-only", base).splitlines()
    untracked = _git("ls-files", "--others", "--exclude-standard").splitlines()
    return sorted(set(tracked) | set(untracked))


def is_allowed(path: str) -> bool:
    return any(path == a or (a.endswith("/") and path.startswith(a)) for a in ALLOWED)


def _refresh_module():
    spec = importlib.util.spec_from_file_location("refresh", SCRAPER / "update_model_refresh.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot_problems(changed: list[str], download=None) -> list[str]:
    """Changed official snapshots must equal their official file and recorded hash."""
    refresh = _refresh_module()
    manifest = refresh.read(refresh.MANIFEST)
    download = download or (lambda url: urllib.request.urlopen(url, timeout=120).read())
    problems = []
    for benchmark, spec in manifest["officialBenchmarks"].items():
        path = refresh.MANIFEST.parent / spec["snapshot"]
        relative = path.relative_to(ROOT).as_posix()
        if relative not in changed:
            continue
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != spec["sha256"]:
            problems.append(f"{relative}: does not match the SHA-256 recorded in the manifest")
        if spec["sourceUrl"] != refresh.OFFICIAL_URLS[benchmark]:
            problems.append(f"{benchmark}: manifest sourceUrl is not the official URL")
        elif download(refresh.OFFICIAL_URLS[benchmark]) != content:
            problems.append(f"{relative}: differs from the official file at {spec['sourceUrl']}")
    return problems


def reproducibility_problems() -> list[str]:
    """Re-run the importers and the refresh script; the data must not change."""
    before = {path: (ROOT / path).read_bytes() for path in GENERATED}
    for command in (
        [sys.executable, str(SCRAPER / "src" / "run_importers.py")],
        [sys.executable, str(SCRAPER / "update_model_refresh.py")],
    ):
        subprocess.run(command, cwd=ROOT, check=True, capture_output=True)
    problems = []
    for path, content in before.items():
        if (ROOT / path).read_bytes() != content:
            problems.append(
                f"{path}: differs from what the importers and update_model_refresh.py "
                "produce, so it was edited by hand"
            )
            (ROOT / path).write_bytes(content)
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description="Check the agent's changes.")
    parser.add_argument("--base", required=True, help="commit before the agent ran")
    args = parser.parse_args()

    changed = changed_paths(args.base)
    problems = [f"{path}: the agent may not change this file" for path in changed if not is_allowed(path)]
    problems += snapshot_problems(changed)
    problems += reproducibility_problems()
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
