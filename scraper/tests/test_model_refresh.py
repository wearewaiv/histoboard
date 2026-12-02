"""Guard official provenance, complete panel replacement and reproducibility."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'frontend/src/data'
spec = importlib.util.spec_from_file_location('refresh', ROOT / 'scraper/update_model_refresh.py')
refresh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refresh)


class RefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = refresh.read(refresh.MANIFEST)
        cls.models = {m['id']: m for m in refresh.read(DATA / 'models.json')}
        cls.results = refresh.read(DATA / 'results.json')

    def copy_data(self, target):
        for name in ['models', 'results', 'rankings', 'tasks']:
            shutil.copy(DATA / f'{name}.json', target)

    def test_import_is_idempotent_and_preserves_unrelated_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.copy_data(target)
            other = lambda rows: [r for r in rows if r['source'] not in refresh.OFFICIAL_URLS]
            before = other(refresh.read(target / 'results.json'))
            refresh.apply_refresh(target, self.manifest)
            once = {p.name: p.read_bytes() for p in target.iterdir()}
            refresh.apply_refresh(target, self.manifest)
            self.assertEqual(once, {p.name: p.read_bytes() for p in target.iterdir()})
            self.assertEqual(before, other(refresh.read(target / 'results.json')))

    def test_rejects_unofficial_sources_and_tampered_snapshots(self):
        panel = self.manifest['officialBenchmarks']['eva']
        for patch in [{'sourceUrl': 'https://arxiv.org/abs/model-paper'}, {'sha256': 'wrong'}]:
            with self.assertRaises(AssertionError):
                refresh.official_results('eva', {**panel, **patch})
        for key in ['results', 'evaluations', 'thunderRankings']:
            with self.assertRaises(AssertionError):
                refresh.apply_refresh(DATA, {**self.manifest, key: []})

    def test_full_replacement_removes_nonofficial_rows_and_ranks(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.copy_data(target)
            rows = refresh.read(target / 'results.json')
            ranks = refresh.read(target / 'rankings.json')
            for benchmark, mid, task in [('eva', 'aignostics_rudolfv_2', 'bach'), ('hest', 'slideflow_mettle_1', 'hest_idc')]:
                rows.append(dict(source=benchmark, modelId=mid, taskId=task, value=.999, rank=1))
                ranks[benchmark][mid] = dict(avgRank=1, taskCount=1)
            refresh.write(target / 'results.json', rows)
            refresh.write(target / 'rankings.json', ranks)
            refresh.write(target / 'evaluations.json', [{'obsolete': True}])
            refresh.apply_refresh(target, self.manifest)
            clean = refresh.read(target / 'results.json')
            clean_ranks = refresh.read(target / 'rankings.json')
            self.assertFalse(any(r['source'] == 'eva' and r['modelId'].startswith('aignostics_rudolfv_2') for r in clean))
            self.assertFalse(any(r['source'] == 'hest' and r['modelId'].startswith('slideflow_mettle') for r in clean))
            self.assertNotIn('aignostics_rudolfv_2', clean_ranks['eva'])
            self.assertNotIn('slideflow_mettle_1', clean_ranks['hest'])
            self.assertFalse((target / 'evaluations.json').exists())

    def test_official_rosters_and_source_values(self):
        for benchmark, count in [('eva', 15), ('hest', 26), ('pathorob', 27), ('thunder', 28)]:
            rows, ranks = refresh.official_results(benchmark, self.manifest['officialBenchmarks'][benchmark])
            self.assertEqual(len({r['modelId'] for r in rows}), count)
            self.assertTrue(all(r['sourceUrl'] == refresh.OFFICIAL_URLS[benchmark] for r in rows))
            if benchmark == 'thunder':
                self.assertTrue(all(r['taskCount'] == 6 for r in ranks.values()))
                ece = next(r for r in rows if r['modelId'] == 'hist_ai_hibou_b' and r['taskId'] == 'thunder_calibration')
                self.assertAlmostEqual(ece['value'], .032)
        mettle = [r for r in self.results if r['source'] == 'pathorob' and r['modelId'] == 'slideflow_mettle_1_5']
        self.assertEqual({r['taskId']: r['value'] for r in mettle}, {'pathorob_tcga_2x2': .878, 'pathorob_camelyon': .946, 'pathorob_tolkach_esca': .968})
        self.assertFalse(any(r['source'] == 'pathorob' and r['modelId'] == 'slideflow_mettle_1' for r in self.results))
        for mid in ['slideflow_mettle_1', 'slideflow_mettle_1_5']:
            self.assertTrue(next(r for r in self.results if r['modelId'] == mid and r['taskId'] == 'croma_aggregate')['benchmarkSelected'])

    def test_valid_results_and_no_invented_scores(self):
        keys = [(r['modelId'], r['taskId']) for r in self.results]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(r['modelId'] in self.models for r in self.results))
        self.assertFalse(any(r['modelId'] == 'octopath_nemo_open' or r['modelId'].startswith('prism_omni_') for r in self.results))
        self.assertFalse(any(r['source'] == 'pathobench' for r in self.results))
        self.assertEqual(refresh.read(DATA / 'rankings.json')['pathobench'], {})
        self.assertNotIn('distillpath', json.dumps(self.models).lower())
        self.assertIn('medarc_spectra_openmidnight_1_0', self.models)
        self.assertIn('medarc_spectra_openmidnight_1_1', self.models)

    def test_audit_covers_every_benchmark_and_matches_visible_sources(self):
        audit = refresh.read(ROOT / 'scraper/data/source_audit_2026_12_02.json')
        benchmarks = {b['id']: b for b in refresh.read(DATA / 'benchmarks.json')}
        self.assertEqual(set(benchmarks), {b['id'] for b in audit['benchmarks']})
        for entry in audit['benchmarks']:
            benchmark = benchmarks[entry['id']]
            self.assertEqual(entry['sourceUrl'], benchmark['resultsUrl'])
            self.assertEqual(benchmark['sourceCheckedAt'], audit['checkedAt'])
            self.assertEqual(entry['linkStatus'], 200)
            rows = [r for r in self.results if r['source'] == entry['id']]
            self.assertEqual(len(rows), entry['resultRows'])
            self.assertEqual(len({r['modelId'] for r in rows}), entry['models'])
        publications = {b['id'] for b in benchmarks.values() if b['sourceKind'] == 'benchmark-publication'}
        self.assertEqual(publications, {'stamp', 'bc_survival_gustafsson'})


if __name__ == '__main__':
    unittest.main()
