#!/usr/bin/env python3
"""Refresh the reviewed snapshot of an official benchmark source.

Downloads the benchmark's official file (the URL is fixed in
update_model_refresh.OFFICIAL_URLS, never passed in), saves it byte for byte
as its snapshot in scraper/data/official/, and records its SHA-256 and the
retrieval date in the refresh manifest. Then run update_model_refresh.py to
replace the panel from it.

The snapshot is never edited by hand: scores always come from the official
file. Model-name mappings (`modelMap`, `excludedModels`) are still reviewed and
edited in the manifest.

Usage:
    python3 scraper/fetch_official_snapshot.py <eva|hest|pathorob|thunder>
"""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import sys
import urllib.request
from pathlib import Path

SCRAPER = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("refresh", SCRAPER / "update_model_refresh.py")
refresh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(refresh)


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "histoboard-snapshot"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def update_snapshot(benchmark: str, content: bytes, today: str, manifest_path: Path = refresh.MANIFEST) -> bool:
    """Store `content` as the benchmark's snapshot and record it in the manifest.

    Returns whether the snapshot changed.
    """
    manifest = refresh.read(manifest_path)
    spec = manifest["officialBenchmarks"][benchmark]
    assert spec["sourceUrl"] == refresh.OFFICIAL_URLS[benchmark], "Non-official benchmark source"
    digest = hashlib.sha256(content).hexdigest()
    if digest == spec["sha256"]:
        return False
    (manifest_path.parent / spec["snapshot"]).write_bytes(content)
    spec["sha256"] = digest
    spec["retrievedAt"] = today
    refresh.write(manifest_path, manifest)
    return True


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] not in refresh.OFFICIAL_URLS:
        print(f"usage: fetch_official_snapshot.py <{'|'.join(refresh.OFFICIAL_URLS)}>", file=sys.stderr)
        return 2
    benchmark = argv[0]
    url = refresh.OFFICIAL_URLS[benchmark]
    print(f"Fetching {url}")
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    if update_snapshot(benchmark, download(url), today):
        print(f"Snapshot of {benchmark} updated. Review its modelMap, then run update_model_refresh.py.")
    else:
        print(f"Snapshot of {benchmark} is already current.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
