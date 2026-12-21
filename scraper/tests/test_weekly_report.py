"""The weekly monitor's hashing, importer report, data summary and email."""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import import_report  # noqa: E402
from src.data_summary import summarize  # noqa: E402
from src.upstream import content_hash, github_file, is_unchanged, raw_hash  # noqa: E402
from src.weekly_report import (  # noqa: E402
    attention_items,
    email_text,
    group_sources,
    pr_body,
    subject,
    token_warning,
)


def source(benchmark, name, status="changed", importer="update_x.py", commits=()):
    return {"benchmark": benchmark, "name": name, "status": status,
            "importer": importer, "commits": list(commits)}


def facts(**overrides):
    base = {"date": "2026-12-27", "source_count": 26, "groups": [], "data": [],
            "imports": {"unmapped": {}, "failed": {}},
            "tests": {"passed": True, "failures": []},
            "fetch_failed": [], "attention": [], "token_expiry": None}
    base.update(overrides)
    return base


class HashTests(unittest.TestCase):
    def test_json_formatting_does_not_change_the_hash(self):
        compact = '{"b": 1, "a": [1, 2]}'
        reformatted = '{\n  "a": [1, 2],\n  "b": 1\n}\n'
        self.assertEqual(content_hash(compact, "json"), content_hash(reformatted, "json"))
        self.assertNotEqual(content_hash(compact, "json"), content_hash('{"a": [2, 1], "b": 1}', "json"))
        # Other types, and JSON that does not parse, are hashed as fetched.
        self.assertEqual(content_hash("a,b\n", "csv"), raw_hash("a,b\n"))
        self.assertEqual(content_hash("{oops", "json"), raw_hash("{oops"))

    def test_hashes_stored_before_normalization_still_match(self):
        content = '{"a": 1}'
        self.assertTrue(is_unchanged(raw_hash(content), content, "json"))
        self.assertTrue(is_unchanged(content_hash(content, "json"), content, "json"))
        self.assertFalse(is_unchanged(raw_hash('{"a": 2}'), content, "json"))
        self.assertFalse(is_unchanged(None, content, "json"))

    def test_github_file_urls(self):
        self.assertEqual(
            github_file("https://raw.githubusercontent.com/kaiko-ai/eva/main/tools/data/x.csv"),
            {"owner": "kaiko-ai", "repo": "eva", "ref": "main", "path": "tools/data/x.csv"},
        )
        self.assertEqual(
            github_file("https://media.githubusercontent.com/media/wearewaiv/sepia/main/docs/m.json"),
            {"owner": "wearewaiv", "repo": "sepia", "ref": "main", "path": "docs/m.json"},
        )
        self.assertIsNone(github_file("https://arxiv.org/html/2604.24679"))


class ImportReportTests(unittest.TestCase):
    def test_records_unmapped_models_and_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reports" / "import_report.json"
            import_report.reset(path)
            import_report.record_unmapped("sepia", ["mettle15"], path)
            import_report.record_unmapped("sepia", ["mettle15", "new_model"], path)
            import_report.record_unmapped("croma", [], path)
            import_report.record_failure("update_croma_data.py", "KeyError: 'model'", path)
            self.assertEqual(
                import_report.load(path),
                {"unmapped": {"sepia": ["mettle15", "new_model"]},
                 "failed": {"update_croma_data.py": "KeyError: 'model'"}},
            )


class DataSummaryTests(unittest.TestCase):
    def test_summarizes_only_changed_benchmarks(self):
        tasks = [{"id": "s_t1", "benchmarkId": "s"}, {"id": "e_t1", "benchmarkId": "e"}]
        row = lambda model, task, value, source: {  # noqa: E731
            "modelId": model, "taskId": task, "value": value, "source": source}
        old = [row("m1", "s_t1", 0.9, "s"), row("m2", "s_t1", 0.8, "s"),
               row("m1", "s_aggregate", 1.5, "s"), row("m1", "e_t1", 0.5, "e")]
        new = [row("m1", "s_t1", 0.91, "s"), row("m3", "s_t1", 0.95, "s"),
               row("m1", "s_aggregate", 2.0, "s"), row("m1", "e_t1", 0.5, "e")]
        old_rank = {"s": {"m1": {"avgRank": 1}, "m2": {"avgRank": 2}}, "e": {"m1": {"avgRank": 1}}}
        new_rank = {"s": {"m3": {"avgRank": 1}, "m1": {"avgRank": 2}}, "e": {"m1": {"avgRank": 1}}}
        summary = summarize(old, new, old_rank, new_rank, tasks,
                            {"m1": "Model 1", "m2": "Model 2", "m3": "Model 3"}, {"s": "Bench S"})
        self.assertEqual(summary, [{
            "id": "s", "name": "Bench S", "added": ["Model 3"], "removed": ["Model 2"],
            # The aggregate row is not a score.
            "scores_changed": 1,
            "top_before": ["Model 1", "Model 2"], "top_after": ["Model 3", "Model 1"],
        }])


class ReportTests(unittest.TestCase):
    def test_sources_are_grouped_by_benchmark(self):
        commit = {"date": "2026-12-16", "message": "Mettle 1.5 replaces Mettle 1", "url": "u"}
        groups = group_sources([
            source("Sepia", "Sepia (models.json)", commits=[commit]),
            source("Sepia", "Sepia (results.json)", commits=[commit]),
            source("Sepia", "Sepia (datasets.json)", status="unchanged"),
            source("EVA Benchmark", "EVA Benchmark", importer=None),
            source("STAMP Benchmark", "STAMP Benchmark", status="fetch_failed"),
        ])
        self.assertEqual([g["benchmark"] for g in groups], ["Sepia", "EVA Benchmark"])
        self.assertEqual(groups[0]["files"], ["models.json", "results.json"])
        self.assertEqual(groups[0]["commits"], [commit])

    def test_what_needs_attention(self):
        groups = group_sources([source("EVA Benchmark", "EVA Benchmark", importer=None),
                                source("Sepia", "Sepia (models.json)")])
        imports = {"unmapped": {"sepia": ["mettle15"], "sepia_her2_robustness": ["mettle15"]},
                   "failed": {"update_croma_data.py": "Traceback\nKeyError: 'model'"}}
        data = [{"name": "Sepia", "removed": ["Mettle 1"]}, {"name": "CRoMa", "removed": []}]
        tests = {"passed": False, "failures": ["test_sepia"]}
        items = attention_items(groups, imports, data, tests,
                                {"sepia": "Sepia", "sepia_her2_robustness": "Sepia HER2 Robustness"})
        self.assertEqual(len(items), 5)
        # One line for the model both Sepia boards skipped.
        self.assertTrue(items[0].startswith("Sepia, Sepia HER2 Robustness: upstream model(s) not mapped"))
        self.assertIn("mettle15", items[0])
        self.assertEqual(items[1], "Importer update_croma_data.py failed and wrote nothing: KeyError: 'model'")
        self.assertTrue(items[2].startswith("EVA Benchmark: changed upstream, no importer"))
        self.assertTrue(items[3].startswith("Sepia: model(s) removed from Histoboard: Mettle 1."))
        self.assertEqual(items[4], "Scraper tests failed: test_sepia. Update the data or the tests.")
        self.assertEqual(attention_items([], {"unmapped": {}, "failed": {}}, [],
                                         {"passed": True, "failures": []}, {}), [])

    def test_quiet_week(self):
        quiet = facts()
        self.assertEqual(subject(quiet), "[Histoboard] No benchmark changes this week")
        text = email_text(quiet, None, "https://run", date(2026, 12, 27))
        self.assertIn("All 26 monitored sources are unchanged since last week.", text)
        self.assertIn("Workflow run: https://run", text)
        self.assertNotIn("NEEDS ATTENTION", text)

    def test_week_with_changes_needing_attention(self):
        changed = facts(
            groups=[{"benchmark": "Sepia", "importer": "update_sepia_data.py",
                     "files": ["models.json"],
                     "commits": [{"date": "2026-12-16", "message": "Mettle 1.5", "url": "https://c"}]}],
            data=[{"name": "Sepia", "added": [], "removed": ["Mettle 1"], "scores_changed": 0,
                   "top_before": ["A", "B", "C"], "top_after": ["A", "B", "C"]}],
            attention=["Sepia: upstream model(s) not mapped"],
            fetch_failed=["STAMP Benchmark"],
        )
        self.assertEqual(subject(changed), "[Histoboard] Changes: Sepia (needs attention)")
        text = email_text(changed, "https://pr/1", None, date(2026, 12, 27))
        self.assertIn("- Sepia (auto-imported): models.json\n    2026-12-16  Mettle 1.5", text)
        self.assertIn("- Sepia: removed Mettle 1; no scores changed; top 3 unchanged", text)
        self.assertIn("Pull request (draft, needs attention): https://pr/1", text)
        self.assertIn("Could not fetch: STAMP Benchmark.", text)
        # The email describes the changes; it never carries data or diffs.
        self.assertNotIn("```", text)
        body = pr_body(changed, None, date(2026, 12, 27))
        self.assertIn("- [ ] Sepia: upstream model(s) not mapped", body)
        self.assertIn("[Mettle 1.5](https://c)", body)

    def test_token_warning(self):
        today = date(2026, 12, 27)
        self.assertIsNone(token_warning(None, today))
        self.assertIsNone(token_warning("2027-06-01", today))
        self.assertIn("expires on 2027-01-05 (in 9 days)", token_warning("2027-01-05", today))
        self.assertIn("has expired", token_warning("2026-12-20", today))


if __name__ == "__main__":
    unittest.main()
