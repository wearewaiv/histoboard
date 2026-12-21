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

    def test_sepia_panel_reproduces_the_official_board(self):
        tasks = [t for t in refresh.read(DATA / 'tasks.json') if t['benchmarkId'] == 'sepia']
        rows = [r for r in self.results if r['source'] == 'sepia' and r['taskId'] != 'sepia_aggregate']
        official = {r['modelId']: r['value'] for r in self.results if r['taskId'] == 'sepia_aggregate'}
        self.assertEqual((len(tasks), len(official), len(rows)), (22, 22, 22 * 22))
        self.assertNotIn('sepia_aggregate', {t['id'] for t in tasks})
        by_model, by_task = defaultdict(list), defaultdict(list)
        for row in rows:
            self.assertTrue(row['ciLower'] <= row['value'] <= row['ciUpper'])
            by_model[row['modelId']].append(row['rank'])
            by_task[row['taskId']].append(row)
        # Stored ranks follow the scores, and their unweighted mean is the published mean rank.
        for column in by_task.values():
            ordered = sorted(column, key=lambda r: r['value'], reverse=True)
            self.assertEqual([r['rank'] for r in ordered], list(range(1, 23)))
        for mid, ranks in by_model.items():
            self.assertAlmostEqual(mean(ranks), official[mid], delta=.005 + 1e-9)
        self.assertEqual(official['waiv_squall'], 4.5)
        self.assertEqual(official['aignostics_rudolfv_2'], 4.77)
        self.assertEqual(official['hust_stainnet_base'], 17.64)
        self.assertEqual(official['slideflow_mettle_1_5'], 11.18)
        self.assertEqual(sorted(official, key=official.get)[:3], ['waiv_squall', 'aignostics_rudolfv_2', 'mahmood_lab_uni2'])
        rankings = refresh.read(DATA / 'rankings.json')['sepia']
        self.assertEqual({mid: r['avgRank'] for mid, r in rankings.items()}, official)
        self.assertTrue(all(r['taskCount'] == 22 for r in rankings.values()))
        # Since 2026-12-16 Sepia lists Mettle 1.5 (`slideflow-labs/mettle-1.5`); Mettle 1 left its board.
        self.assertIn('slideflow_mettle_1_5', official)
        self.assertNotIn('slideflow_mettle_1', official)
        external = {t['id']: t['externalOf'] for t in tasks if 'externalOf' in t}
        self.assertEqual(external, {'sepia_deepliif_bc': 'sepia_deepliif', 'sepia_her2match': 'sepia_adel',
                                    'sepia_tum_her2_gt450': 'sepia_adel', 'sepia_tum_her2_at2': 'sepia_adel'})

    def test_sepia_her2_robustness_reproduces_the_official_board(self):
        bench = 'sepia_her2_robustness'
        tasks = [t for t in refresh.read(DATA / 'tasks.json') if t['benchmarkId'] == bench]
        self.assertEqual([t['id'].removeprefix(bench + '_') for t in tasks], ['gt450', 'at2', 'agreement', 'retrieval'])
        rows = [r for r in self.results if r['source'] == bench and r['taskId'] != bench + '_aggregate']
        board = sorted((r for r in self.results if r['taskId'] == bench + '_aggregate'), key=lambda r: r['displayRank'])
        self.assertEqual((len(rows), len(board)), (22 * 4, 22))
        self.assertEqual([r['displayRank'] for r in board], list(range(1, 23)))
        by_model = defaultdict(dict)
        for row in rows:
            by_model[row['modelId']][row['taskId']] = row
            # Retrieval is published without an interval; the three QWK metrics with one.
            self.assertEqual('ciLower' in row, not row['taskId'].endswith('_retrieval'))
            if 'ciLower' in row:
                self.assertTrue(row['ciLower'] <= row['value'] <= row['ciUpper'])
        # Mean of the four stored ranks is the published mean rank; ties keep the published order.
        for entry in board:
            self.assertEqual(mean(r['rank'] for r in by_model[entry['modelId']].values()), entry['value'])
        self.assertEqual([r['value'] for r in board], sorted(r['value'] for r in board))
        self.assertEqual([(r['modelId'], r['value']) for r in board[:5]],
                         [('genbio_ai_genbio_pathfm', 3.75), ('aignostics_rudolfv_2', 4.5), ('slideflow_mettle_1_5', 5.25),
                          ('paige_ai_virchow2', 5.75), ('octopath_nemo_open', 6.5)])
        self.assertEqual(by_model['slideflow_mettle_1_5'][bench + '_retrieval']['rank'], 1)
        self.assertEqual(by_model['waiv_squall'][bench + '_retrieval']['rank'], 2)
        rankings = refresh.read(DATA / 'rankings.json')[bench]
        self.assertEqual(list(rankings), [r['modelId'] for r in board])
        self.assertEqual([r['avgScore'] for r in rankings.values()], [r['value'] for r in board])
        # The two grading columns are the main board's TUM-HER2 columns.
        main = {(r['modelId'], r['taskId']): r for r in self.results if r['source'] == 'sepia'}
        for mid, cells in by_model.items():
            for scanner in ('gt450', 'at2'):
                shared, original = cells[f'{bench}_{scanner}'], main[(mid, f'sepia_tum_her2_{scanner}')]
                self.assertEqual([shared[k] for k in ('value', 'ciLower', 'ciUpper')], [original[k] for k in ('value', 'ciLower', 'ciUpper')])

    def test_sepia_importer_refuses_data_it_cannot_reproduce(self):
        module_spec = importlib.util.spec_from_file_location('sepia', ROOT / 'scraper/update_sepia_data.py')
        sepia = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(sepia)
        # HER2 robustness board: two models tied on mean rank, ordered by mean raw value.
        def robustness(model, values, ranks, mean_rank, position):
            row = {'model_id': model, 'mean_rank': mean_rank, 'display_rank': position, 'mean_raw_score': 0}
            for column, value, rank in zip(sepia.ROBUSTNESS_TASK_DEFS, values, ranks):
                row.update({column: value, f'{column}_rank': rank, f'{column}_low': value - .01, f'{column}_high': value + .01})
            return {k: str(v) for k, v in row.items()}
        board = [robustness('uni', (.9, .9, .5, .5), (1, 1, 2, 2), 1.5, 1),
                 robustness('virchow', (.8, .8, .6, .6), (2, 2, 1, 1), 1.5, 2)]
        tasks, entries, aggregate, _ = sepia.build_robustness(board, 'now')
        self.assertEqual((len(tasks), len(entries)), (4, 8))
        self.assertEqual([(e['modelId'], e['value'], e['displayRank']) for e in aggregate],
                         [('mahmood_lab_uni', 1.5, 1), ('paige_ai_virchow', 1.5, 2)])
        self.assertEqual(sum('ciLower' in e for e in entries), 6)
        broken = {
            'board order': [{**board[0], 'display_rank': '2'}, {**board[1], 'display_rank': '1'}],
            'gt450_qwk rank': [{**board[0], 'gt450_qwk_rank': '2'}, board[1]],
            'mean rank': [{**board[0], 'mean_rank': '1.0'}, board[1]],
            'metrics changed': [{**row, 'flip_rate': '0.1', 'flip_rate_rank': '1'} for row in board],
        }
        for message, rows in broken.items():
            with self.subTest(message=message), self.assertRaisesRegex(sepia.SourceError, message):
                sepia.build_robustness(rows, 'now')
        self.assertEqual(sepia.grading_mismatches([{'modelId': 'uni', 'datasetId': 'her2_scanner_gt450', 'value': .8}], board), ['uni'])
        self.assertEqual(sepia.average_ranks({'a': .9, 'b': .7, 'c': .7, 'd': .1}), {'a': 1, 'b': 2.5, 'c': 2.5, 'd': 4})
        datasets = [{'id': key, 'taskType': 'Tile classification', 'isExternal': False, 'sourceDataset': None,
                     'primaryMetricMode': 'max', 'groupOrder': index} for index, key in enumerate(sepia.TASK_DEFS)]
        def panel(scores):
            return [{'modelId': model, 'datasetId': key, 'primaryMetricName': spec['upstreamMetric'],
                     'value': value, 'runTimestamp': 't'} for model, value in scores.items()
                    for key, spec in sepia.TASK_DEFS.items()]
        models = [{'id': 'uni', 'averageRank': 1.0}, {'id': 'virchow', 'averageRank': 2.0}]
        results = panel({'uni': .9, 'virchow': .8})
        tasks, entries, aggregate, notes = sepia.build(models, datasets, results, [], 'now')
        self.assertEqual((len(tasks), len(entries), len(aggregate)), (22, 44, 2))
        self.assertTrue(all('ciLower' not in e for e in entries))  # No interval without a matching run.
        # An unmapped encoder is reported and skipped, yet still counts in the ranks.
        extra = [{'id': 'new_encoder', 'averageRank': 1.0}, {'id': 'uni', 'averageRank': 2.0}, {'id': 'virchow', 'averageRank': 3.0}]
        _, entries, aggregate, notes = sepia.build(extra, datasets, panel({'new_encoder': .95, 'uni': .9, 'virchow': .8}), [], 'now')
        self.assertTrue(any('new_encoder' in note for note in notes))
        self.assertEqual({e['modelId']: e['value'] for e in aggregate}, {'mahmood_lab_uni': 2.0, 'paige_ai_virchow': 3.0})
        self.assertEqual({e['rank'] for e in entries if e['modelId'] == 'mahmood_lab_uni'}, {2})
        cases = {
            'published averageRank': ([{**models[0], 'averageRank': 2.0}, {**models[1], 'averageRank': 1.0}], datasets, results),
            'unknown evaluation column': (models, [*datasets, {**datasets[0], 'id': 'new_cohort'}], results),
            'no longer published': (models, datasets[1:], results),
            'instead of': (models, datasets, [{**results[0], 'primaryMetricName': 'accuracy'}, *results[1:]]),
            'no longer higher-is-better': (models, [{**datasets[0], 'primaryMetricMode': 'min'}, *datasets[1:]], results),
        }
        for message, (m, d, r) in cases.items():
            with self.subTest(message=message), self.assertRaisesRegex(sepia.SourceError, message):
                sepia.build(m, d, r, [], 'now')

    def test_valid_results_and_no_invented_scores(self):
        keys = [(r['modelId'], r['taskId']) for r in self.results]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(r['modelId'] in self.models for r in self.results))
        # Nemo-Open and the OMNI family have no scores of their own to import:
        # only the Sepia repository evaluates two of them.
        unlisted = {r['modelId'] for r in self.results if not r['source'].startswith('sepia')}
        self.assertFalse(any(mid == 'octopath_nemo_open' or mid.startswith('prism_omni_') for mid in unlisted))
        sepia_models = {r['modelId'] for r in self.results if r['source'].startswith('sepia')}
        self.assertEqual({mid for mid in sepia_models if mid.startswith('prism_omni_')}, {'prism_omni_large'})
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
                                  ('update_sepia_data.py', 'MODEL_KEY_MAP'),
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
