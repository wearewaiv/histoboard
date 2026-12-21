"""The benchmark update agent's guard rails, snapshot script and report."""
import hashlib
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

SCRAPER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRAPER))

from src import verify_agent  # noqa: E402
from src.agent_report import compose, parse_agent_output  # noqa: E402

_spec = importlib.util.spec_from_file_location("fetch", SCRAPER / "fetch_official_snapshot.py")
fetch = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fetch)

AGENT = {
    "status": "ready_for_review",
    "subject": "Sepia: Mettle 1.5 replaced Mettle 1, fixed",
    "email_summary": "In short\nSepia swapped Mettle 1 for Mettle 1.5.",
    "pr_comment": "Mapped `mettle15` to Mettle 1.5.",
}


class SnapshotScriptTests(unittest.TestCase):
    def test_records_the_snapshot_and_its_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "manifest.json"
            shutil.copy(fetch.refresh.MANIFEST, manifest)
            (Path(tmp) / "official").mkdir()
            spec = json.loads(manifest.read_text())["officialBenchmarks"]["thunder"]
            current = (fetch.refresh.MANIFEST.parent / spec["snapshot"]).read_bytes()

            # The current file changes nothing.
            self.assertFalse(fetch.update_snapshot("thunder", current, "2027-01-03", manifest))
            self.assertEqual(json.loads(manifest.read_text())["officialBenchmarks"]["thunder"], spec)

            new = current + b"\n<!-- new row -->\n"
            self.assertTrue(fetch.update_snapshot("thunder", new, "2027-01-03", manifest))
            updated = json.loads(manifest.read_text())["officialBenchmarks"]["thunder"]
            self.assertEqual(updated["sha256"], hashlib.sha256(new).hexdigest())
            self.assertEqual(updated["retrievedAt"], "2027-01-03")
            self.assertEqual((Path(tmp) / spec["snapshot"]).read_bytes(), new)

    def test_only_official_benchmarks(self):
        self.assertEqual(fetch.main(["sinai"]), 2)


class VerifyAgentTests(unittest.TestCase):
    def test_allowed_paths(self):
        for path in ["scraper/update_sepia_data.py", "scraper/data/official/eva.csv",
                     "scraper/tests/test_model_refresh.py", "frontend/src/data/models.json",
                     "CHANGELOG.md", "frontend/src/app/news/page.tsx"]:
            self.assertTrue(verify_agent.is_allowed(path), path)
        for path in [".github/workflows/scrape.yml", ".github/agent/benchmark-update.md",
                     "scraper/src/verify_agent.py", "scraper/data/source_hashes.json",
                     "frontend/src/data/benchmarks.json", "frontend/src/app/page.tsx",
                     "scraper/data/official_extra.csv"]:
            self.assertFalse(verify_agent.is_allowed(path), path)

    def test_unchanged_snapshots_are_not_downloaded(self):
        def fail(url):
            raise AssertionError(f"downloaded {url}")
        self.assertEqual(verify_agent.snapshot_problems([], download=fail), [])

    def test_snapshot_must_match_the_official_file(self):
        refresh = verify_agent._refresh_module()
        manifest = refresh.read(refresh.MANIFEST)
        spec = manifest["officialBenchmarks"]["eva"]
        path = (refresh.MANIFEST.parent / spec["snapshot"]).relative_to(verify_agent.ROOT).as_posix()
        content = (verify_agent.ROOT / path).read_bytes()
        self.assertEqual(verify_agent.snapshot_problems([path], download=lambda url: content), [])
        problems = verify_agent.snapshot_problems([path], download=lambda url: content + b"x")
        self.assertEqual(len(problems), 1)
        self.assertIn("differs from the official file", problems[0])


class AgentReportTests(unittest.TestCase):
    def compose(self, agent, verify="success", problems=(), pushed=True, tests="success"):
        return compose(agent, "[Histoboard] Changes: Sepia (needs attention)",
                       "Histoboard weekly benchmark check.\nNEEDS ATTENTION\n- mettle15\n",
                       "https://pr/1", verify, list(problems), pushed, tests, "https://run")

    def test_parse_agent_output(self):
        self.assertEqual(parse_agent_output(json.dumps(AGENT)), AGENT)
        self.assertIsNone(parse_agent_output(""))
        self.assertIsNone(parse_agent_output("not json"))
        self.assertIsNone(parse_agent_output(json.dumps({"status": "ready_for_review"})))

    def test_agent_summary_goes_on_top_of_the_report(self):
        result = self.compose(AGENT)
        self.assertEqual(result["subject"], "[Histoboard] Sepia: Mettle 1.5 replaced Mettle 1, fixed")
        email = result["email"]
        self.assertTrue(email.startswith("In short\nSepia swapped Mettle 1 for Mettle 1.5."))
        self.assertIn("Pull request: https://pr/1 (ready for your review)", email)
        self.assertIn("passed the workflow's checks and were pushed", email)
        # The weekly report's facts stay below, to check the summary against.
        self.assertLess(email.index("In short"), email.index("Details from the automated check"))
        self.assertIn("NEEDS ATTENTION\n- mettle15", email)
        self.assertIn("Mapped `mettle15` to Mettle 1.5.", result["comment"])

    def test_rejected_changes(self):
        result = self.compose(AGENT, verify="failure", pushed=False,
                              problems=["frontend/src/data/results.json: edited by hand"])
        self.assertEqual(result["subject"],
                         "[Histoboard] Changes: Sepia (needs attention) (agent's changes rejected)")
        self.assertIn("rejected the agent's changes, so nothing was pushed", result["email"])
        self.assertIn("results.json: edited by hand", result["comment"])
        self.assertNotIn("(ready for your review)", result["email"])

    def test_push_failed(self):
        result = compose(AGENT, "[Histoboard] Changes: Sepia (needs attention)", "", "https://pr/1",
                         "success", [], False, "success", None, push_outcome="failure")
        self.assertTrue(result["subject"].endswith("(agent's changes not pushed)"))
        self.assertIn("pushing them to the PR failed", result["email"])
        self.assertNotIn("made no file changes", result["email"])

    def test_agent_did_not_finish(self):
        result = self.compose(None, verify="skipped", pushed=False, tests="skipped")
        self.assertTrue(result["subject"].endswith("(agent did not finish)"))
        self.assertTrue(result["email"].startswith("Pull request: https://pr/1"))
        self.assertIn("The agent did not finish", result["email"])


if __name__ == "__main__":
    unittest.main()
