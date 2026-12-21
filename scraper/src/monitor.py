#!/usr/bin/env python3
"""
Benchmark Data Source Monitor

Checks every benchmark data source for changes:
1. Fetches the current content of each source
2. Compares its SHA-256 hash with the one stored in data/source_hashes.json
   (JSON sources are hashed after parsing, so formatting changes are ignored)
3. For a changed GitHub-hosted source, lists the upstream commits that touched
   it since the stored hashes last changed on main
4. Stores the new hashes and writes the result to data/reports/monitor.json,
   which `src.weekly_report` turns into the weekly email and PR description

The monitor does not judge the changes: the weekly report does, together with
what the importers did. It exits 0 unless it crashes.

Usage:
    python -m src.monitor
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import httpx
from rich.console import Console

from .config import DATA_SOURCES, DataSource
from .upstream import content_hash, is_unchanged, last_hash_update, upstream_commits

console = Console()

SCRAPER_DIR = Path(__file__).parent.parent
DATA_DIR = SCRAPER_DIR / "data"
HASHES_FILE = DATA_DIR / "source_hashes.json"
MONITOR_FILE = DATA_DIR / "reports" / "monitor.json"


# =============================================================================
# Markdown section extraction
# =============================================================================


def normalize_for_matching(text: str) -> tuple[str, set[str]]:
    """Lowercase, turn hyphens/underscores into spaces and drop punctuation.

    Returns the normalized string and its set of words.
    """
    normalized = text.lower().replace("-", " ").replace("_", " ")
    normalized = re.sub(r"[^\w\s]", "", normalized)
    return normalized, set(normalized.split())


def extract_section(content: str, section_id: str) -> str:
    """Extract a section from markdown content, matching its header loosely.

    Handles variations like emojis, dates and capitalization:
    - "hest-benchmark-results" matches "## HEST-Benchmark results (01.14.26)"
    - "up-to-date-rank-sum-leaderboard" matches "## 🏆 Up-to-date Rank-sum Leaderboard"

    Returns an empty string if no header matches.
    """
    section_normalized, section_words = normalize_for_matching(section_id)
    in_section = False
    section_lines: list[str] = []
    section_level = 0

    for line in content.split("\n"):
        header_match = re.match(r"^(#{1,6})\s+(.+)$", line)
        if header_match:
            level = len(header_match.group(1))
            header_normalized, header_words = normalize_for_matching(header_match.group(2).strip())
            overlap = len(section_words & header_words) / len(section_words) if section_words else 0
            # Match on 50%+ word overlap or an exact substring.
            if overlap >= 0.5 or section_normalized in header_normalized:
                in_section = True
                section_level = level
                section_lines.append(line)
                continue
            if in_section and level <= section_level:
                break
        if in_section:
            section_lines.append(line)

    return "\n".join(section_lines)


# =============================================================================
# Fetching and hashes
# =============================================================================


def fetch_content(source: DataSource, client: httpx.Client) -> Optional[str]:
    """Fetch a source: text for csv/json/html, the configured section for
    markdown, hex for binary files. None if the fetch failed."""
    try:
        response = client.get(source.url, follow_redirects=True, timeout=60.0)
        response.raise_for_status()
        if source.type == "binary":
            return response.content.hex()
        content = response.text
        if source.type in ("readme", "markdown") and source.section:
            content = extract_section(content, source.section)
        return content
    except Exception as e:
        console.print(f"[red]Error fetching {source.id}: {e}[/red]")
        return None


def load_hashes() -> dict[str, str]:
    if HASHES_FILE.exists():
        return json.loads(HASHES_FILE.read_text())
    return {}


def save_hashes(hashes: dict[str, str]) -> None:
    HASHES_FILE.parent.mkdir(parents=True, exist_ok=True)
    HASHES_FILE.write_text(json.dumps(hashes, indent=2))


# =============================================================================
# Main logic
# =============================================================================


def check_sources() -> tuple[list[dict], dict[str, str]]:
    """Check every source. Returns (per-source results, hashes to store)."""
    stored = load_hashes()
    new_hashes: dict[str, str] = {}
    results: list[dict] = []
    since = None

    with httpx.Client() as client:
        for source in DATA_SOURCES:
            console.print(f"[blue]Checking {source.name}...[/blue]")
            result = {
                "id": source.id,
                "name": source.name,
                "benchmark": source.benchmark_name,
                "importer": source.importer,
                "url": source.url,
                "commits": [],
            }
            content = fetch_content(source, client)
            old_hash = stored.get(source.id)

            if content is None:
                # Keep the old hash: the source is checked again next week.
                console.print("[yellow]  Skipped (fetch failed)[/yellow]")
                result["status"] = "fetch_failed"
                if old_hash is not None:
                    new_hashes[source.id] = old_hash
            elif is_unchanged(old_hash, content, source.type):
                console.print("[green]  No changes[/green]")
                result["status"] = "unchanged"
                # Keep the stored hash as it is, even in its older raw form:
                # rewriting it would change source_hashes.json, and the run
                # would open a PR for nothing.
                new_hashes[source.id] = old_hash
            else:
                console.print("[yellow]  CHANGE DETECTED[/yellow]")
                result["status"] = "new" if old_hash is None else "changed"
                new_hashes[source.id] = content_hash(content, source.type)
                if since is None:
                    since = last_hash_update() or ""
                result["commits"] = upstream_commits(source.url, since or None)

            results.append(result)

    return results, new_hashes


def main() -> int:
    console.print("[bold]Histoboard Benchmark Monitor[/bold]")
    console.print(f"Checking {len(DATA_SOURCES)} data sources...\n")

    results, new_hashes = check_sources()
    save_hashes(new_hashes)

    MONITOR_FILE.parent.mkdir(parents=True, exist_ok=True)
    MONITOR_FILE.write_text(
        json.dumps(
            {"checked_at": datetime.now(timezone.utc).isoformat(), "sources": results},
            indent=2,
            ensure_ascii=False,
        )
    )

    changed = [r["id"] for r in results if r["status"] in ("changed", "new")]
    failed = [r["id"] for r in results if r["status"] == "fetch_failed"]
    console.print(f"\nChanged: {', '.join(changed) or 'none'}")
    if failed:
        console.print(f"[yellow]Could not fetch: {', '.join(failed)}[/yellow]")
    console.print(f"[green]Result saved to {MONITOR_FILE}[/green]")
    return 0


if __name__ == "__main__":
    exit(main())
