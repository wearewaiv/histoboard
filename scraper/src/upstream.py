"""
Helpers for the monitor that need no third-party packages: content hashing
and the upstream commit history of GitHub-hosted sources.
"""

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from typing import Optional

#: Commits listed per changed source, newest first.
MAX_COMMITS = 5

# raw.githubusercontent.com/<owner>/<repo>/<ref>/<path> and the Git LFS media
# host, media.githubusercontent.com/media/<owner>/<repo>/<ref>/<path>.
_GITHUB_FILE = re.compile(
    r"^https://(?:raw\.githubusercontent\.com|media\.githubusercontent\.com/media)"
    r"/(?P<owner>[^/]+)/(?P<repo>[^/]+)/(?P<ref>[^/]+)/(?P<path>.+)$"
)


def raw_hash(content: str) -> str:
    """SHA-256 of the content as fetched (the monitor's original hash)."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def content_hash(content: str, source_type: str) -> str:
    """SHA-256 of the content, ignoring formatting for JSON sources.

    A JSON source is hashed after parsing and re-serializing with sorted keys,
    so reindenting or reordering keys upstream is not reported as a change.
    Other types, and JSON that does not parse, are hashed as fetched.
    """
    if source_type == "json":
        try:
            parsed = json.loads(content)
        except ValueError:
            return raw_hash(content)
        canonical = json.dumps(parsed, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return raw_hash(canonical)
    return raw_hash(content)


def is_unchanged(stored_hash: Optional[str], content: str, source_type: str) -> bool:
    """Whether content matches the stored hash.

    Hashes stored before JSON normalization are raw hashes: accept those too,
    so switching the hash does not report every JSON source as changed. They
    are kept until the source changes, then stored in the normalized form.
    """
    if stored_hash is None:
        return False
    return stored_hash in (content_hash(content, source_type), raw_hash(content))


def github_file(url: str) -> Optional[dict]:
    """Owner, repo, ref and path of a GitHub-hosted file URL, or None."""
    match = _GITHUB_FILE.match(url)
    return match.groupdict() if match else None


def github_get(api_path: str, token: Optional[str] = None):
    """GET from the GitHub REST API. Returns (parsed JSON, response headers)."""
    request = urllib.request.Request(
        f"https://api.github.com/{api_path.lstrip('/')}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "histoboard-monitor"},
    )
    token = token if token is not None else os.environ.get("GH_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8")), dict(response.headers)


def upstream_commits(url: str, since: Optional[str]) -> list[dict]:
    """Commits that touched a GitHub-hosted source file since an ISO date.

    Returns [{"date", "message", "url"}], newest first, at most MAX_COMMITS.
    Empty for sources not on GitHub or when the API call fails: the commit
    list is context for the reader, never a reason to fail the run.
    """
    location = github_file(url)
    if location is None:
        return []
    query = f"path={location['path']}&sha={location['ref']}&per_page={MAX_COMMITS}"
    if since:
        query += f"&since={since}"
    try:
        commits, _ = github_get(f"repos/{location['owner']}/{location['repo']}/commits?{query}")
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        print(f"  Could not list upstream commits for {url}: {error}")
        return []
    return [
        {
            "date": commit["commit"]["committer"]["date"][:10],
            "message": commit["commit"]["message"].splitlines()[0],
            "url": commit["html_url"],
        }
        for commit in commits
    ]


def last_hash_update(repository: Optional[str] = None) -> Optional[str]:
    """When source_hashes.json last changed on main: the date of the last check
    whose result was merged. Upstream commits after it are the new ones."""
    repository = repository or os.environ.get("GITHUB_REPOSITORY", "wearewaiv/histoboard")
    try:
        commits, _ = github_get(
            f"repos/{repository}/commits?path=scraper/data/source_hashes.json&sha=main&per_page=1"
        )
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        print(f"  Could not read the last hash update: {error}")
        return None
    return commits[0]["commit"]["committer"]["date"] if commits else None
