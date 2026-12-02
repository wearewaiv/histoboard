#!/usr/bin/env python3
"""Refresh model metadata and replace panels from official repository snapshots.

Model cards/papers may describe models but never supply benchmark results.
Snapshot hashes and explicit source-name mappings make the offline import auditable.
CRoMa has its own official-repository importer, update_croma_data.py.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path(__file__).parent / "data/model_refresh_2026_12.json"
OFFICIAL_URLS = {
    "eva": "https://raw.githubusercontent.com/kaiko-ai/eva/main/tools/data/leaderboards/pathology.csv",
    "hest": "https://raw.githubusercontent.com/mahmoodlab/HEST/main/README.md",
    "pathorob": "https://raw.githubusercontent.com/bifold-pathomics/PathoROB/main/README.md",
    "thunder": "https://raw.githubusercontent.com/MICS-Lab/thunder/main/docs/leaderboards.md",
}


def read(path: Path):
    return json.loads(path.read_text())


def write(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False))


class ThunderTable(HTMLParser):
    """Read only the current official rank-sum table, not historical panels."""
    def __init__(self):
        super().__init__()
        self.active = False
        self.cell = None
        self.row = []
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == 'table' and dict(attrs).get('id') == 'ranksumTableUpToDate':
            self.active = True
        if self.active:
            if tag == 'tr': self.row = []
            if tag == 'td': self.cell = ''

    def handle_data(self, data):
        if self.active and self.cell is not None: self.cell += data

    def handle_endtag(self, tag):
        if not self.active: return
        if tag == 'td':
            self.row.append(self.cell.strip())
            self.cell = None
        if tag == 'tr' and self.row: self.rows.append(self.row)
        if tag == 'table': self.active = False


def official_results(benchmark: str, spec: dict) -> tuple[list[dict], dict]:
    assert spec['sourceUrl'] == OFFICIAL_URLS[benchmark], 'Non-official benchmark source'
    snapshot = MANIFEST.parent / spec['snapshot']
    raw = snapshot.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == spec['sha256'], 'Snapshot hash mismatch'
    text = raw.decode('utf-8')
    entries, thunder_rankings, seen = [], {}, set()

    def add(name, task_ids, values, protocol):
        if name in spec.get('excludedModels', {}):
            assert name not in spec['modelMap'], 'Model cannot be included and excluded'
            return None
        model_id = spec['modelMap'][name]  # Fail on unknown names; never fuzzy-match versions.
        assert model_id not in seen, f'Duplicate model: {name}'
        seen.add(model_id)
        assert len(task_ids) == len(values)
        for task_id, value in zip(task_ids, values):
            entries.append(dict(modelId=model_id, taskId=task_id, value=value,
                                source=benchmark, sourceUrl=spec['sourceUrl'],
                                retrievedAt=spec['retrievedAt'], protocol=protocol))
        return model_id

    if benchmark == 'eva':
        for row in csv.DictReader(text.splitlines()):
            cells = [(k.replace('/', '_'), float(v)) for k, v in row.items() if k != 'model' and v]
            add(row['model'], [k for k, _ in cells], [v for _, v in cells],
                'Official EVA pathology.csv; task metrics and split identities are retained as published.')
    elif benchmark == 'hest':
        task_ids = ['hest_' + t for t in ['idc', 'prad', 'paad', 'skcm', 'coad', 'read', 'ccrcc', 'luad', 'lymph_idc']]
        for line in text.splitlines():
            match = re.match(r'^\|\s*\[([^\]]+)\]\([^\n]+?\)\s*\|\s*0\.\d+', line)
            if match:
                values = [float(v.strip()) for v in line.strip('|').split('|')[2:]]
                add(match[1], task_ids, values,
                    'Official HEST repository leaderboard; PCA-256 ridge regression, nine tasks, Pearson correlation.')
    elif benchmark == 'pathorob':
        table = text.split('## Leaderboard: Robustness Index', 1)[1].split('Results for models', 1)[0]
        for line in table.splitlines():
            if not re.match(r'^\|\s*\d+\s*\|', line): continue
            cells = [c.strip() for c in line.strip('|').split('|')]
            name = re.sub(r'<sup>.*?</sup>', '', cells[1]).strip()
            add(name, ['pathorob_tcga_2x2', 'pathorob_camelyon', 'pathorob_tolkach_esca'],
                [float(v) for v in cells[2:5]],
                'Official PathoROB repository robustness-index leaderboard. Repository-listed external-result footnotes are retained.')
    elif benchmark == 'thunder':
        table = ThunderTable(); table.feed(text)
        for cells in table.rows:
            if cells[1] != 'Histopathology': continue
            values = [float(c.split()[0]) for c in cells[3:]]
            ranks = [int(re.search(r'\((\d+)\)', c)[1]) for c in cells[3:9]]
            mid = add(cells[0], ['thunder_' + t for t in ['knn', 'linear_prob', 'few_shot', 'segmentation', 'calibration', 'adversarial', 'ranksum']],
                      [v / 100 for v in values[:-1]] + [values[-1]],
                      'Official repository 16-dataset panel, six task families; percentage scores divided by 100. Rank sum retains the complete upstream field including natural-image controls.')
            thunder_rankings[mid] = dict(avgRank=round(mean(ranks), 4), taskCount=6, avgScore=values[-1])
    assert seen == set(spec['modelMap'].values()), 'Official roster differs from mapped snapshot'
    return entries, thunder_rankings


def apply_refresh(data_dir: Path, manifest: dict) -> None:
    assert not {'results', 'evaluations', 'thunderRankings'} & manifest.keys(), 'Use official repository snapshots, not supplied evaluation rows'
    models = {model['id']: model for model in read(data_dir / 'models.json')}
    models.update({model['id']: model for model in manifest['models']})
    assert all(m.get('domain') == 'pathology' for m in models.values()), 'Only reviewed pathology models belong in the catalog'
    tasks = {task['id']: task for task in read(data_dir / 'tasks.json')}
    panels = manifest['officialBenchmarks']
    assert set(panels) == set(OFFICIAL_URLS)
    results = [r for r in read(data_dir / 'results.json') if r['source'] not in panels]
    rankings = read(data_dir / 'rankings.json')
    for benchmark, spec in panels.items():
        entries, official_ranks = official_results(benchmark, spec)
        for entry in entries:
            assert entry['modelId'] in models
            if entry['taskId'] != 'thunder_ranksum':
                assert tasks[entry['taskId']]['benchmarkId'] == benchmark
                assert 0 <= entry['value'] <= 1
        results.extend(entries)
        if benchmark == 'thunder':
            rankings[benchmark] = official_ranks
            continue
        by_task, by_model = defaultdict(list), defaultdict(list)
        for entry in entries: by_task[entry['taskId']].append(entry)
        for rows in by_task.values():
            previous, rank = None, 0
            for position, row in enumerate(sorted(rows, key=lambda r: r['value'], reverse=True), 1):
                if row['value'] != previous: rank = position
                row['rank'], previous = rank, row['value']
                by_model[row['modelId']].append(row)
        rankings[benchmark] = {
            mid: dict(avgRank=round(mean(r['rank'] for r in rows), 4), taskCount=len(rows),
                      complete=len(rows) == sum(t['benchmarkId'] == benchmark for t in tasks.values()),
                      avgScore=round(mean(r['value'] for r in rows), 4))
            for mid, rows in sorted(by_model.items())
        }
    # Keep unchanged rows in place so the source replacement stays reviewable.
    updates = {(r['modelId'], r['taskId']): r for r in results if r['source'] in panels}
    ordered = []
    for old in read(data_dir / 'results.json'):
        key = (old['modelId'], old['taskId'])
        if old['source'] not in panels:
            ordered.append(old)
        elif key in updates:
            ordered.append(updates.pop(key))
    ordered.extend(updates.values())
    results = ordered
    write(data_dir / 'models.json', list(models.values()))
    write(data_dir / 'results.json', results)
    write(data_dir / 'rankings.json', rankings)
    # Remove the retired author-evaluation store when upgrading an older checkout.
    (data_dir / 'evaluations.json').unlink(missing_ok=True)


if __name__ == '__main__':
    apply_refresh(ROOT / 'frontend/src/data', read(MANIFEST))
    print('Replaced benchmark panels from official repository snapshots.')
