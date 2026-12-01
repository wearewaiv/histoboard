"""Guard provenance, protocol separation and deterministic offline regeneration."""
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
        cls.groups = {g['id']: g for g in cls.manifest['evaluations']}

    def test_import_is_idempotent_and_preserves_unrelated_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            for name in ['models', 'results', 'rankings', 'tasks']:
                shutil.copy(DATA / f'{name}.json', target)
            before = [r for r in refresh.read(target / 'results.json') if r['source'] == 'croma']
            refresh.apply_refresh(target, self.manifest)
            once = {p.name: p.read_bytes() for p in target.iterdir()}
            refresh.apply_refresh(target, self.manifest)
            self.assertEqual(once, {p.name: p.read_bytes() for p in target.iterdir()})
            self.assertEqual(before, [r for r in refresh.read(target / 'results.json') if r['source'] == 'croma'])

    def test_unique_results_and_valid_model_references(self):
        keys = [(r['modelId'], r['taskId']) for r in self.results]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(r['modelId'] in self.models for r in self.results))
        for group in self.groups.values():
            columns = {c['id'] for c in group['columns']}
            self.assertTrue(group['sourceUrl'].startswith('https://'))
            for row in group['rows']:
                self.assertIn(row['modelId'], self.models)
                self.assertEqual(columns, set(row['values']))
                self.assertTrue(all(0 <= v <= 1 for v in row['values'].values()))
                if 'uncertainty' in row:
                    self.assertTrue(row['uncertaintyLabel'])
                    self.assertTrue(set(row['uncertainty']).issubset(columns))

    def test_no_invented_scores_or_metric_substitutions(self):
        self.assertFalse(any(r['modelId'] == 'octopath_nemo_open' for r in self.results))
        self.assertFalse(any(r['modelId'].startswith('prism_omni_') for r in self.results))
        # Rudolf's classification BAcc cannot replace main AUROC/QWK tasks.
        for r in self.manifest['results']:
            if r['modelId'].startswith('aignostics_rudolfv_2') and r['source'] == 'eva':
                self.assertNotIn(r['taskId'], ['mhist', 'pcam', 'camelyon17', 'panda'])
            self.assertTrue(r['sourceUrl'] and r['protocol'] and r['retrievedAt'])

    def test_versions_protocols_and_uncertainty_remain_distinct(self):
        self.assertIn('medarc_spectra_openmidnight_1_0', self.models)
        self.assertIn('medarc_spectra_openmidnight_1_1', self.models)
        g = self.groups['spectra-cptac']
        self.assertEqual(len(g['columns']), 39)  # 38 tasks + mean
        self.assertEqual(len(g['rows']), 7)
        self.assertAlmostEqual(g['rows'][0]['values']['mean'], .687)
        self.assertEqual(self.groups['spectra-thunder']['rows'][0]['uncertaintyLabel'], '2 SD, 3 seeds')
        self.assertNotEqual(self.groups['omni-released-thunder']['rows'][1]['values']['linear'], self.groups['omni-paper-thunder']['rows'][1]['values']['linear'])

    def test_official_thunder_and_croma_panels(self):
        self.assertTrue(all(r['taskCount'] == 6 for r in self.manifest['thunderRankings'].values()))
        for mid in ['slideflow_mettle_1', 'slideflow_mettle_1_5']:
            entry = next(r for r in self.results if r['modelId'] == mid and r['taskId'] == 'croma_aggregate')
            self.assertTrue(entry['benchmarkSelected'])

if __name__ == '__main__':
    unittest.main()
