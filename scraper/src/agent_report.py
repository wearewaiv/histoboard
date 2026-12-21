"""
The PR comment and email after the benchmark update agent ran.

The email starts with the agent's plain-language summary and keeps the
weekly report's factual sections below it, so the summary can be checked
against them. If the agent did not finish, or the workflow's checks rejected
its changes, the email says so and the weekly report is sent as it was.

Usage (from the repository root):
    python3 scraper/src/agent_report.py --report-dir <dir with weekly/> \\
        --pr-url <url> --agent-outcome <success|failure> \\
        --verify-file <file> --verify-outcome <success|failure|skipped> \\
        --tests-outcome <success|failure|skipped> --pushed <true|false> \\
        --run-url <url> --out <dir>

The agent's structured output is read from the AGENT_OUTPUT environment
variable, never from the command line.
"""

import argparse
import json
import os
from pathlib import Path
from typing import Optional

STATUS_TEXT = {
    "ready_for_review": "ready for your review",
    "needs_decision": "needs a decision from you",
    "not_fixed": "not fixed, diagnosis only",
}


def parse_agent_output(raw: Optional[str]) -> Optional[dict]:
    """The agent's structured output, or None if it is missing or incomplete."""
    if not raw or not raw.strip():
        return None
    try:
        output = json.loads(raw)
    except ValueError:
        return None
    required = ("status", "subject", "email_summary", "pr_comment")
    if not isinstance(output, dict) or not all(isinstance(output.get(k), str) for k in required):
        return None
    return output


def _outcome_note(agent: Optional[dict], verify_outcome: str, problems: list[str],
                  pushed: bool, tests_outcome: str, push_outcome: str = "success") -> list[str]:
    """What happened to the agent's changes, one line each."""
    if agent is None:
        return ["The agent did not finish, so nothing was changed. The weekly report below is unchanged."]
    if verify_outcome == "failure":
        return ["The workflow's checks rejected the agent's changes, so nothing was pushed:"] + [
            f"  - {problem}" for problem in problems
        ]
    if push_outcome == "failure":
        return ["The agent's changes passed the workflow's checks, but pushing them to the PR "
                "failed, so they are not on the PR yet. See the workflow run."]
    lines = ["The agent's changes passed the workflow's checks and were pushed to the PR."
             if pushed else "The agent made no file changes."]
    if pushed and tests_outcome == "failure":
        lines.append("The scraper tests still fail after its changes.")
    return lines


def compose(agent: Optional[dict], report_subject: str, report_email: str, pr_url: str,
            verify_outcome: str, problems: list[str], pushed: bool, tests_outcome: str,
            run_url: Optional[str], push_outcome: str = "success") -> dict:
    """Return {"subject", "email", "comment"}."""
    notes = _outcome_note(agent, verify_outcome, problems, pushed, tests_outcome, push_outcome)
    rejected = agent is not None and (verify_outcome == "failure" or push_outcome == "failure")

    if agent is None or rejected:
        suffix = (" (agent did not finish)" if agent is None
                  else " (agent's changes not pushed)" if push_outcome == "failure"
                  else " (agent's changes rejected)")
        subject = report_subject + suffix
    else:
        subject = f"[Histoboard] {agent['subject'].removeprefix('[Histoboard]').strip()}"

    email = []
    if agent is not None:
        email += [agent["email_summary"].strip(), ""]
    email += [f"Pull request: {pr_url}" + (
        f" ({STATUS_TEXT.get(agent['status'], agent['status'])})" if agent and not rejected else "")]
    email += notes
    email += ["", "-" * 60, "Details from the automated check", "", report_email.strip()]

    comment = ["### Benchmark update agent", ""]
    if agent is not None:
        comment += [agent["pr_comment"].strip(), ""]
    comment += ["---", ""] + [f"> {line}" if line.strip() else ">" for line in notes]
    if run_url:
        comment += ["", f"[Workflow run]({run_url})"]

    return {"subject": subject, "email": "\n".join(email).rstrip() + "\n",
            "comment": "\n".join(comment).rstrip() + "\n"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Compose the agent's PR comment and email.")
    parser.add_argument("--report-dir", type=Path, required=True)
    parser.add_argument("--pr-url", required=True)
    parser.add_argument("--agent-outcome", default="failure")
    parser.add_argument("--verify-file", type=Path)
    parser.add_argument("--verify-outcome", default="skipped")
    parser.add_argument("--tests-outcome", default="skipped")
    parser.add_argument("--pushed", default="false")
    parser.add_argument("--push-outcome", default="skipped")
    parser.add_argument("--run-url")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    agent = parse_agent_output(os.environ.get("AGENT_OUTPUT")) if args.agent_outcome == "success" else None
    weekly = args.report_dir / "weekly"
    report_subject = (weekly / "subject.txt").read_text().strip() if (weekly / "subject.txt").exists() \
        else "[Histoboard] Benchmark update agent"
    report_email = (weekly / "email.txt").read_text() if (weekly / "email.txt").exists() else ""
    problems = []
    if args.verify_file and args.verify_file.exists():
        problems = [line for line in args.verify_file.read_text().splitlines() if line.strip()]

    result = compose(agent, report_subject, report_email, args.pr_url, args.verify_outcome,
                     problems, args.pushed == "true", args.tests_outcome, args.run_url,
                     args.push_outcome)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "subject.txt").write_text(result["subject"])
    (args.out / "email.txt").write_text(result["email"])
    (args.out / "comment.md").write_text(result["comment"])
    print(result["subject"])
    print(result["email"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
