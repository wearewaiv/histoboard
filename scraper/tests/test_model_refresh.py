"""Guard official provenance, complete panel replacement and reproducibility."""
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from collections import defaultdict
from statistics import mean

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
        for benchmark, count in [('eva', 15), ('hest', 25), ('pathorob', 27), ('thunder', 29)]:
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
        thunder = {r['taskId']: r['value'] for r in self.results if r['source'] == 'thunder' and r['modelId'] == 'slideflow_mettle_1_5'}
        expected = {'knn': .819, 'linear_prob': .846, 'few_shot': .777, 'segmentation': .693,
                    'calibration': .047, 'adversarial': .405, 'ranksum': 49}
        self.assertEqual(set(thunder), {'thunder_' + t for t in expected})
        for task, value in expected.items():
            self.assertAlmostEqual(thunder['thunder_' + task], value)
        self.assertFalse(any(r['source'] == 'thunder' and r['modelId'] == 'slideflow_mettle_1' for r in self.results))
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
            # An entry re-checked after the audit carries its own date.
            self.assertEqual(benchmark['sourceCheckedAt'], entry.get('checkedAt', audit['checkedAt']))
            self.assertEqual(entry['linkStatus'], 200)
            rows = [r for r in self.results if r['source'] == entry['id']]
            self.assertEqual(len(rows), entry['resultRows'])
            self.assertEqual(len({r['modelId'] for r in rows}), entry['models'])
        publications = {b['id'] for b in benchmarks.values() if b['sourceKind'] == 'benchmark-publication'}
        self.assertEqual(publications, {'stamp', 'bc_survival_gustafsson'})

    def test_pathology_scope_for_every_benchmark_and_importer(self):
        self.assertTrue(all(m.get('domain') == 'pathology' for m in self.models.values()))
        self.assertNotIn('meta_ai_resnet50_imagenet', self.models)
        self.assertFalse(any(m['pretrainingData'] == 'ImageNet-1K' for m in self.models.values()))
        benchmarks = refresh.read(DATA / 'benchmarks.json')
        rankings = refresh.read(DATA / 'rankings.json')
        for benchmark in benchmarks:
            mid = benchmark['id']
            with self.subTest(benchmark=mid):
                self.assertTrue(set(rankings[mid]).issubset(self.models))
                rows = [r for r in self.results if r['source'] == mid]
                self.assertTrue(all(r['modelId'] in self.models for r in rows))
        for panel in self.manifest['officialBenchmarks'].values():
            self.assertTrue(set(panel['modelMap'].values()).issubset(self.models))
        for filename, mapping in [('update_croma_data.py', 'MODEL_KEY_MAP'),
                                  ('update_pfm_densebench_data.py', 'MODEL_KEY_MAP'),
                                  ('update_stanford_data.py', 'MODEL_NAME_MAP')]:
            module_spec = importlib.util.spec_from_file_location('updater', ROOT / 'scraper' / filename)
            module = importlib.util.module_from_spec(module_spec)
            module_spec.loader.exec_module(module)
            self.assertTrue(set(getattr(module, mapping).values()).issubset(self.models), filename)
        self.assertIn('sichuan_retccl', self.models)  # Pathology-trained ResNets remain eligible.
        self.assertIn('toronto_ciga', self.models)

    def test_refresh_rejects_unreviewed_model_and_keeps_generic_source_row_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            self.copy_data(target)
            manifest = {**self.manifest, 'models': [*self.manifest['models'],
                {'id': 'generic_baseline', 'name': 'Generic vision baseline'}]}
            with self.assertRaisesRegex(AssertionError, 'Only reviewed pathology'):
                refresh.apply_refresh(target, manifest)
        panel = self.manifest['officialBenchmarks']['hest']
        self.assertIn('ResNet50', panel['excludedModels'])
        rows, _ = refresh.official_results('hest', panel)
        self.assertEqual(len(rows), 25 * 9)
        self.assertTrue(all(r['modelId'] in self.models for r in rows))

    def test_derived_ranks_use_only_the_retained_pathology_field(self):
        rankings = refresh.read(DATA / 'rankings.json')
        for benchmark in ['pathbench', 'sinai', 'hest']:
            by_task, by_model = defaultdict(list), defaultdict(list)
            for row in self.results:
                if row['source'] == benchmark:
                    by_task[row['taskId']].append(row)
            for rows in by_task.values():
                for row in rows:
                    rank = 1 + sum(other['value'] > row['value'] for other in rows)
                    by_model[row['modelId']].append(rank)
            for mid, ranks in by_model.items():
                self.assertEqual(rankings[benchmark][mid]['avgRank'], round(mean(ranks), 4))


if __name__ == '__main__':
    unittest.main()
