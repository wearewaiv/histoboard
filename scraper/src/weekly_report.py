"""
The weekly monitor's email and pull request description.

Combines, for one run:
- data/reports/monitor.json: which upstream sources changed, with their commits
- data/reports/import_report.json: unmapped models and failed importers
- the change to Histoboard's data files since the run's base commit
- the scraper test result and the MONITOR_PR_TOKEN expiry date

and writes, to the output directory: subject.txt and email.txt for the email,
pr_body.md for the pull request, and attention.txt ("true" or "false").
The email describes the changes but never includes them: the data and code
are in the pull request.

Usage (from scraper/):
    python -m src.weekly_report --base <sha> --tests-outcome success \\
        --tests-log data/reports/tests.log [--pr-url <url>] --out data/reports/weekly
"""

import argparse
import json
import os
import urllib.error
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

from . import import_report
from .data_summary import summarize_worktree
from .upstream import github_get

REPORTS_DIR = Path(__file__).resolve().parent.parent / "data" / "reports"
MONITOR_FILE = REPORTS_DIR / "monitor.json"
DATA_DIR = Path(__file__).resolve().parents[2] / "frontend" / "src" / "data"

#: Warn when MONITOR_PR_TOKEN expires within this many days.
TOKEN_WARNING_DAYS = 14

MANUAL_UPDATE_HINT = (
    "no importer: update it manually (DEVELOPER_GUIDE.md, section on the model refresh)"
)


# =============================================================================
# Facts
# =============================================================================


def token_expiry(repository: str) -> Optional[str]:
    """Expiry date (YYYY-MM-DD) of the token in GH_TOKEN, if it has one."""
    if not os.environ.get("GH_TOKEN"):
        return None
    try:
        _, headers = github_get(f"repos/{repository}")
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        print(f"Could not check the token expiry: {error}")
        return None
    headers = {key.lower(): value for key, value in headers.items()}
    expiry = headers.get("github-authentication-token-expiration")
    return expiry[:10] if expiry else None


def tests_summary(outcome: str, log: Optional[Path]) -> dict:
    """{"passed": bool, "failures": [test names]} from the unittest log."""
    failures: list[str] = []
    if log and log.exists():
        for line in log.read_text(errors="replace").splitlines():
            if line.startswith(("FAIL: ", "ERROR: ")):
                failures.append(line.split(": ", 1)[1].split(" ", 1)[0])
    return {"passed": outcome == "success", "failures": failures}


def group_sources(sources: list[dict]) -> list[dict]:
    """Changed sources grouped by benchmark, in config order."""
    groups: dict[str, dict] = {}
    for source in sources:
        if source["status"] not in ("changed", "new"):
            continue
        group = groups.setdefault(
            source["benchmark"],
            {"benchmark": source["benchmark"], "importer": source["importer"],
             "files": [], "commits": []},
        )
        # "Sepia (models.json)" is listed as "models.json" under Sepia.
        prefix = f"{source['benchmark']} ("
        file_name = source["name"]
        if file_name.startswith(prefix) and file_name.endswith(")"):
            file_name = file_name[len(prefix):-1]
        group["files"].append(file_name)
        for commit in source["commits"]:
            if commit not in group["commits"]:
                group["commits"].append(commit)
    for group in groups.values():
        group["commits"].sort(key=lambda c: c["date"], reverse=True)
    return list(groups.values())


def _by_models(models_by_name: dict[str, list[str]]) -> list[tuple[str, str]]:
    """Group names that share the same models: [(models, names)], both joined."""
    grouped: dict[tuple[str, ...], list[str]] = {}
    for name, models in models_by_name.items():
        grouped.setdefault(tuple(models), []).append(name)
    return [(", ".join(models), ", ".join(names)) for models, names in grouped.items()]


def attention_items(
    groups: list[dict],
    imports: dict,
    data: list[dict],
    tests: dict,
    benchmark_names: dict[str, str],
) -> list[str]:
    """What a person has to look at, one sentence each."""
    items = []
    # Benchmarks from one importer usually share their models (Sepia and its
    # HER2 board): one line per set of models, naming every benchmark.
    for models, names in _by_models(
        {benchmark_names.get(b, b): m for b, m in imports["unmapped"].items()}
    ):
        items.append(
            f"{names}: upstream model(s) not mapped to a Histoboard model, so skipped: "
            f"{models}. Map them in the importer's MODEL_KEY_MAP (or list them in "
            "SKIPPED_MODELS with a reason) on the PR branch, then re-run it."
        )
    for importer, detail in imports["failed"].items():
        last_line = detail.strip().splitlines()[-1] if detail.strip() else ""
        items.append(f"Importer {importer} failed and wrote nothing: {last_line}")
    for group in groups:
        if not group["importer"]:
            items.append(f"{group['benchmark']}: changed upstream, {MANUAL_UPDATE_HINT}.")
    for models, names in _by_models({d["name"]: d["removed"] for d in data if d["removed"]}):
        items.append(
            f"{names}: model(s) removed from Histoboard: {models}. "
            "Check that upstream removed or renamed them."
        )
    if not tests["passed"]:
        failing = f": {', '.join(tests['failures'])}" if tests["failures"] else ""
        items.append(f"Scraper tests failed{failing}. Update the data or the tests.")
    return items


def collect(base: str, tests_outcome: str, tests_log: Optional[Path], repository: str) -> dict:
    monitor = json.loads(MONITOR_FILE.read_text())
    imports = import_report.load()
    data = summarize_worktree(base)
    benchmark_names = {
        b["id"]: b["name"]
        for b in json.loads((DATA_DIR / "benchmarks.json").read_text())
    }
    groups = group_sources(monitor["sources"])
    tests = tests_summary(tests_outcome, tests_log)
    return {
        "date": monitor["checked_at"][:10],
        "source_count": len(monitor["sources"]),
        "groups": groups,
        "data": data,
        "imports": imports,
        "tests": tests,
        "fetch_failed": [s["name"] for s in monitor["sources"] if s["status"] == "fetch_failed"],
        "attention": attention_items(groups, imports, data, tests, benchmark_names),
        "token_expiry": token_expiry(repository),
    }


# =============================================================================
# Rendering
# =============================================================================


def token_warning(expiry: Optional[str], today: date) -> Optional[str]:
    if not expiry:
        return None
    days = (date.fromisoformat(expiry) - today).days
    if days > TOKEN_WARNING_DAYS:
        return None
    when = "has expired" if days < 0 else f"expires on {expiry} (in {days} days)"
    return (
        f"The MONITOR_PR_TOKEN secret {when}. Create a new token and run: "
        "gh secret set MONITOR_PR_TOKEN --repo wearewaiv/histoboard"
    )


def subject(facts: dict) -> str:
    # Upstream benchmarks that changed; Histoboard's names if only its data did.
    names = [g["benchmark"] for g in facts["groups"]] or [d["name"] for d in facts["data"]]
    if not names and not facts["attention"]:
        return "[Histoboard] No benchmark changes this week"
    text = f"[Histoboard] Changes: {', '.join(dict.fromkeys(names))}" if names else "[Histoboard] Weekly check"
    return text + (" (needs attention)" if facts["attention"] else "")


def _data_line(entry: dict) -> str:
    parts = []
    if entry["added"]:
        parts.append(f"added {', '.join(entry['added'])}")
    if entry["removed"]:
        parts.append(f"removed {', '.join(entry['removed'])}")
    changed = entry["scores_changed"]
    parts.append(
        "no scores changed" if changed == 0
        else "1 score changed" if changed == 1
        else f"{changed} scores changed"
    )
    if entry["top_before"] != entry["top_after"]:
        parts.append(
            f"top {len(entry['top_after'])} now {', '.join(entry['top_after']) or 'empty'}"
            f" (was {', '.join(entry['top_before']) or 'empty'})"
        )
    else:
        parts.append("top 3 unchanged")
    return f"{entry['name']}: " + "; ".join(parts)


def _notes(facts: dict, today: date) -> list[str]:
    notes = []
    if facts["fetch_failed"]:
        notes.append(
            f"Could not fetch: {', '.join(facts['fetch_failed'])}. Checked again next week."
        )
    warning = token_warning(facts["token_expiry"], today)
    if warning:
        notes.append(warning)
    return notes


def email_text(facts: dict, pr_url: Optional[str], run_url: Optional[str], today: date) -> str:
    lines = [f"Histoboard weekly benchmark check, {facts['date']}.", ""]
    if not facts["groups"] and not facts["data"] and not facts["attention"]:
        lines += [f"All {facts['source_count']} monitored sources are unchanged since last week.", ""]
    if facts["attention"]:
        lines += ["NEEDS ATTENTION"] + [f"- {item}" for item in facts["attention"]] + [""]
    if facts["groups"]:
        lines.append("CHANGED UPSTREAM")
        for group in facts["groups"]:
            how = "auto-imported" if group["importer"] else "manual update needed"
            lines.append(f"- {group['benchmark']} ({how}): {', '.join(group['files'])}")
            for commit in group["commits"]:
                lines.append(f"    {commit['date']}  {commit['message']}")
        lines.append("")
    if facts["data"]:
        lines.append("CHANGES ON HISTOBOARD")
        lines += [f"- {_data_line(entry)}" for entry in facts["data"]]
        lines.append("")
    if pr_url:
        state = "draft, needs attention" if facts["attention"] else "ready for review"
        lines += [f"Pull request ({state}): {pr_url}", ""]
    notes = _notes(facts, today)
    if notes:
        lines += ["NOTES"] + [f"- {note}" for note in notes] + [""]
    if run_url:
        lines.append(f"Workflow run: {run_url}")
    return "\n".join(lines).rstrip() + "\n"


def pr_body(facts: dict, run_url: Optional[str], today: date) -> str:
    lines = [f"Automated update from the weekly benchmark check of {facts['date']}.", ""]
    if facts["attention"]:
        lines += [
            "## Needs attention",
            "",
            "This PR is a draft until these are handled. Fix them on this branch, "
            "then mark the PR ready for review.",
            "",
        ]
        lines += [f"- [ ] {item}" for item in facts["attention"]] + [""]
    if facts["groups"]:
        lines += ["## Changed upstream", ""]
        for group in facts["groups"]:
            how = f"imported by `{group['importer']}`" if group["importer"] else "manual update needed"
            lines.append(f"- **{group['benchmark']}** ({how}): {', '.join(group['files'])}")
            for commit in group["commits"]:
                lines.append(f"  - {commit['date']} [{commit['message']}]({commit['url']})")
        lines.append("")
    if facts["data"]:
        lines += ["## Changes on Histoboard", ""]
        lines += [f"- {_data_line(entry)}" for entry in facts["data"]]
        lines += ["", "The data itself is in the Files changed tab.", ""]
    tests = facts["tests"]
    lines += ["## Checks", "", f"- Scraper tests: {'passed' if tests['passed'] else 'failed'}"]
    lines += [f"  - `{name}`" for name in tests["failures"]]
    notes = _notes(facts, today)
    lines += [f"- {note}" for note in notes]
    if run_url:
        lines += ["", f"[Workflow run]({run_url})"]
    return "\n".join(lines).rstrip() + "\n"


# =============================================================================
# CLI
# =============================================================================


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", required=True, help="commit the run started from")
    parser.add_argument("--tests-outcome", default="success")
    parser.add_argument("--tests-log", type=Path)
    parser.add_argument("--pr-url")
    parser.add_argument("--out", type=Path, default=REPORTS_DIR / "weekly")
    args = parser.parse_args()

    repository = os.environ.get("GITHUB_REPOSITORY", "wearewaiv/histoboard")
    run_url = None
    if os.environ.get("GITHUB_RUN_ID"):
        server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        run_url = f"{server}/{repository}/actions/runs/{os.environ['GITHUB_RUN_ID']}"

    facts = collect(args.base, args.tests_outcome, args.tests_log, repository)
    today = datetime.now(timezone.utc).date()

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "facts.json").write_text(json.dumps(facts, indent=2, ensure_ascii=False))
    (args.out / "subject.txt").write_text(subject(facts))
    (args.out / "email.txt").write_text(email_text(facts, args.pr_url, run_url, today))
    (args.out / "pr_body.md").write_text(pr_body(facts, run_url, today))
    (args.out / "attention.txt").write_text("true" if facts["attention"] else "false")
    print((args.out / "subject.txt").read_text())
    print((args.out / "email.txt").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
