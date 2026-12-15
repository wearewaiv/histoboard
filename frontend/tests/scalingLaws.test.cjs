const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const vm = require('node:vm');
const path = require('node:path');
// Transpile the pure calculation module for Node 20 (the CI runtime).
const source = fs.readFileSync(path.join(__dirname, '../src/lib/scalingLaws.ts'), 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
const sandbox = { exports: {} }; vm.runInNewContext(compiled, sandbox);
const { buildSizePerformanceData, buildScalingLawsData, normalizedBenchmarkScores, parseModelParams } = sandbox.exports;
const model = (id, params = '100M') => ({ id, name: id, organization: 'test', params });
const task = (id, benchmarkId) => ({ id, benchmarkId });
const result = (modelId, taskId, value) => ({ modelId, taskId, value });
const select = (...ids) => new Set(ids);

test('THUNDER uses rank sum, not a mixture of F1, ECE and attack drop', () => {
  const tasks = [task('thunder_knn', 'thunder'), task('thunder_ece', 'thunder')];
  const scores = normalizedBenchmarkScores('thunder', tasks, [result('a', 'thunder_ranksum', 10), result('b', 'thunder_ranksum', 30), result('a', 'thunder_knn', .8), result('a', 'thunder_ece', .1)]);
  assert.equal(scores.get('a'), 1); assert.equal(scores.get('b'), 0);
});
test('all official rank aggregates are lower-is-better', () => {
  for (const [bench, id] of [['croma', 'croma_aggregate'], ['pfm_densebench', 'pfm_densebench_avgrank'], ['sepia', 'sepia_aggregate'], ['sepia_her2_robustness', 'sepia_her2_robustness_aggregate']]) {
    const s = normalizedBenchmarkScores(bench, [], [result('a', id, 1), result('b', id, 5)]);
    assert.equal(s.get('a'), 1); assert.equal(s.get('b'), 0);
  }
});
test('partial task coverage cannot improve the reference field or enter a plot', () => {
  const tasks = [task('h1', 'hest'), task('h2', 'hest')];
  const results = [result('a', 'h1', .4), result('a', 'h2', .6), result('b', 'h1', .6), result('b', 'h2', .8), result('partial', 'h1', 1)];
  const points = buildSizePerformanceData([model('a'), model('b'), model('partial')], tasks, results, select('hest'));
  assert.equal(points.length, 2); assert.equal(points[0].performance, 0); assert.equal(points[1].performance, 1);
});
test('every robustness benchmark is required and each benchmark is equally weighted', () => {
  const tasks = [task('p', 'perf'), task('r', 'rob1'), task('s1', 'rob2'), task('s2', 'rob2')];
  const results = [result('a', 'p', .5), result('b', 'p', .5), result('partial', 'p', .9), result('a', 'r', .1), result('b', 'r', .9), result('partial', 'r', .9), result('a', 's1', .9), result('a', 's2', .9), result('b', 's1', .1), result('b', 's2', .1)];
  const points = buildScalingLawsData([model('a'), model('b'), model('partial')], tasks, results, select('perf'), select('rob1', 'rob2'));
  assert.equal(points.length, 2); assert.equal(points[0].robustness, .5); assert.equal(points[1].robustness, .5);
});
test('unknown parameter counts, empty selections and unranked author-only models are omitted', () => {
  assert.equal(parseModelParams('1.1B'), 1100); assert.ok(Number.isNaN(parseModelParams('unknown')));
  assert.ok(Number.isNaN(parseModelParams('~1B')));
  const tasks = [task('p', 'perf')], results = [result('a', 'p', .5), result('unknown', 'p', .8)];
  const models = [model('a'), model('unknown', 'unknown'), model('author-only')];
  assert.equal(buildSizePerformanceData(models, tasks, results, select()).length, 0);
  const points = buildSizePerformanceData(models, tasks, results, select('perf'));
  assert.equal(points.length, 1); assert.equal(points[0].modelId, 'a');
});
test('constant scores are neutral and normalization does not depend on displayed models', () => {
  const tasks = [task('p', 'perf')], results = [result('a', 'p', .5), result('b', 'p', .5)];
  assert.equal(buildSizePerformanceData([model('a')], tasks, results, select('perf'))[0].performance, .5);
  results[1].value = .7;
  assert.equal(buildSizePerformanceData([model('b')], tasks, results, select('perf'))[0].performance, 1);
});
test('partial benchmark panels never receive full-panel ranks or champion badges', () => {
  const source = fs.readFileSync(path.join(__dirname, '../src/lib/benchmarkConfig.ts'), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const context = { exports: {} }; vm.runInNewContext(code, context);
  const ranks = context.exports.computeBenchmarkRanks({ eva: {
    complete: { avgScore: .8, avgRank: 2, taskCount: 13, complete: true },
    partial: { avgScore: .99, avgRank: 1, taskCount: 6, complete: false },
  }});
  assert.equal(ranks.eva.ranks.has('partial'), false);
  assert.equal(ranks.eva.ranks.get('complete'), 1);
});

test('model callouts stay in bounds and do not overlap, including coincident points', () => {
  const source = fs.readFileSync(path.join(__dirname, '../src/lib/scatterLabels.ts'), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const context = { exports: {} }; vm.runInNewContext(code, context);
  for (const target of [42, 374, 200]) {
    const labels = context.exports.placeScatterLabels(Array.from({ length: 16 }, (_, i) => ({ modelId: String(i), targetY: target })), 42, 374);
    assert.equal(labels.length, 16);
    assert.ok(labels[0].labelY >= 42);
    assert.ok(labels.at(-1).labelY <= 374);
    assert.ok(labels.every((label, i) => i === 0 || label.labelY - labels[i - 1].labelY >= 20));
  }
});
test('linear fit recovers a known line and rejects a vertical-only field', () => {
  const source = fs.readFileSync(path.join(__dirname, '../src/lib/regression.ts'), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const context = { exports: {} }; vm.runInNewContext(code, context);
  const fit = context.exports.computeLinearRegression([{ x: 0, y: 1 }, { x: 1, y: 3 }, { x: 2, y: 5 }]);
  assert.equal(fit.slope, 2); assert.equal(fit.intercept, 1); assert.equal(fit.r2, 1);
  assert.equal(context.exports.computeLinearRegression([{ x: 1, y: 0 }, { x: 1, y: 1 }]), null);
});
