# Changelog

## 2026-12-21

### Data updates

- Sepia and Sepia HER2 Robustness: Mettle 1.5 (Slideflow Labs) replaces Mettle 1, as upstream did on 2026-12-16 ([`934eb2f`](https://github.com/wearewaiv/sepia/commit/934eb2ff978829e7c477ec33b0ee10ff3fa1964e)). Sepia's new `mettle15` loads `slideflow-labs/mettle-1.5`, the Mettle 1.5 checkpoint, and is mapped to it; Mettle 1 is no longer on either board. Mettle 1.5 ranks 10th of 22 on Sepia (mean rank 11.18) and 3rd of 22 on Sepia HER2 Robustness (mean rank 5.25), where it has the best own-slide retrieval (Recall@1 0.876). The published mean ranks of the other models move accordingly (Squall 4.50, RudolfV-2 4.77 and UNI2-h 6.86 remain the top 3 on Sepia). Mettle 1 keeps its CRoMa results.

## 2026-12-15

### New benchmarks

- Added [Sepia](https://github.com/wearewaiv/sepia) (Waiv; [paper](https://arxiv.org/abs/2612.16520)), an immunohistochemistry benchmark: 22 frozen foundation models on 22 evaluation columns (17 public datasets and 4 external test sets) across seven task families: instance segmentation, cell detection, semantic segmentation, tile classification, tile regression, slide classification and slide regression. 484 scores, each with the published 95% bootstrap confidence interval, plus the official mean rank of every model.
- Data source: the four files the [official leaderboard](https://wearewaiv.github.io/sepia/leaderboard/) is rendered from (`docs/leaderboard/data/models.json`, `datasets.json`, `results.json` and `test_intervals.csv`, at commit `b947fde`). New importer `scraper/update_sepia_data.py`, run weekly with the monitor; it recomputes the per-column ranks, checks that their mean reproduces every published mean rank, and writes nothing otherwise.
- The benchmark page has a score view and a rank view, filters by task family and organ, and marks external test sets. With columns filtered, models are ordered by their mean rank over the shown columns, which matches the official per-family boards.
- Added Sepia HER2 Robustness, the cross-scanner robustness board of the same framework, as a separate robustness benchmark. 22 models on TUM-HER2-TwoScans, a paired dataset created by the Schüffler Lab at the Technical University of Munich (200 breast cancer HER2 slides scanned on a Leica Aperio GT450 and rescanned on an AT2), ranked on four equally weighted metrics: HER2 grading QWK against the reference grade on each scanner, QWK agreement between the predictions on the two scans, and own-slide tile retrieval Recall@1. Imported from `docs/leaderboard/data/her2_robustness.csv` by the same importer, which checks the component ranks, the mean ranks and the board order against the published ones. The two grading columns are also columns of the main Sepia board, as upstream counts them in both rankings.
- Not ingested: Sepia's composite score and secondary metrics.
- Both boards are available in the scaling plots (not selected by default) through their official mean ranks: Sepia as a performance benchmark, Sepia HER2 Robustness as a robustness benchmark.

### Models

- Added Squall (Waiv, ViT-g/8, closed weights) and Pathryoshka-B (Technical University of Munich, ViT-B/14, distilled from UNI2-h, H-optimus-1 and Virchow2). Both are evaluated on Sepia. Squall ranks first there; Sepia is maintained by Squall's developer, which its model card states.
- Nemo-Open, StainNet-Base and OMNI-L receive their first benchmark rows, from Sepia. Sepia's `mettle` is Mettle 1. The notes of Nemo-Open, StainNet-Base and OMNI-L are updated accordingly.

### Data updates

- THUNDER: added Mettle 1.5 (Slideflow Labs) from the official leaderboard, where it was listed on 2026-12-02, a few hours after the previous sync. Scores: kNN 0.819, linear probe 0.846, few-shot 0.777, segmentation 0.693, ECE 0.047, adversarial 0.405, rank sum 49 (7th). The rank sums of 25 other models move up by 1 or 2. Mettle 1 is still not listed on THUNDER.
- Source hashes re-seeded for the 14 sources flagged by the weekly monitor since 2026-10-15. All other upstream changes (CRoMa's Mettle releases and regenerated results, PathoROB's Mettle 1.5 row, THUNDER's 2026-11-24 additions) were already in the 2026-12-02 sync. Seven sources added on 2026-12-02 had no stored baseline. Patho-Bench's hash moved because its watched URL changed from the Atlas 2 arXiv page to the repository README.

### Fixes

- The CRoMa and PFM-DenseBench importers now replace their rows in place instead of moving them to the end of `results.json`. An unchanged source no longer makes the weekly monitor push a branch.
- The CRoMa importer does the same for its tasks, which it used to move to the end of `tasks.json` once another benchmark followed them.

## 2026-12-02

- Enforced pathology-only scope across all 13 benchmarks and the catalog. Removed ImageNet ResNet50 and 264 results (HKUST PathBench, Sinai SSL, HEST, BC Survival); regenerated affected derived rankings. Added explicit training-domain metadata and cross-benchmark regression checks.

- Audited all 13 benchmark sources; recorded source links, check dates, coverage and limitations. Corrected HEST and PFM-DenseBench links; added the BC Survival paper Source button.
- Restricted scores to official benchmark repositories. Removed the separate study tables and non-official RudolfV-2 EVA/HEST and Mettle HEST rows. BC Survival retains its verified original benchmark paper data; STAMP retains the benchmark publication’s official source workbook.
- Removed Patho-Bench’s 265 Atlas 2 model-paper scores and associated rankings pending an official repository results release.
- Added the official HEST GenBio-PathFM row and current PathoROB Mettle 1.5 row (0.878 / 0.946 / 0.968; mean 0.931). Both Mettle releases remain in official CRoMa.
- Benchmark metrics and confidence intervals use up to four decimal places or the source’s rounding. THUNDER ECE uses decimal units; corrected adversarial units and label to F1-score drop in percentage points.
- Added source allowlist, snapshot integrity, full-panel replacement and provenance regression tests.

## 2026-12-01

### Models and evidence

- Added 23 tile-encoder/checkpoint entries: SPECTRA variants, Mettle 1 and 1.5, OMNI, Nemo-Open, OpenMidnight 1.1, Path Foundation, BEPH, PathoDuet HE/IHC, PathDino, StainNet-Base and GigaPath-Flash tile encoder. Updated all three RudolfV-2 entries.
- Refreshed official THUNDER and CRoMa panels with source and protocol annotations. CRoMa includes both Mettle releases and benchmark-selection flags.
- No benchmark scores are inferred for Nemo-Open or other unbenchmarked catalog entries. Only official benchmark coverage is displayed.
- Linked the broader Pathology Foundation Models catalog on the Models page. News now lists every model family and benchmark addition in this update.

### Website proposal and plots

- Refined Waiv palette, home page, cards and responsive navigation; added skip navigation and reduced-motion support.
- Rebuilt scaling plots with connected model-name callouts, selectable points, a searchable model list and a detail panel. Both plots display a linear fit and R² by default, with CSV export and optional log size axes.
- Corrected rank metric direction, robustness coverage and benchmark weighting in scaling calculations. Complete selected-benchmark coverage is required. Added importer and calculation regression tests to CI.

---

## 2026-10-15

### Models added

| Model ID | Name | Organization |
|---|---|---|
| `caris_hero` | HERO | Caris Life Sciences (ViT-G/14, 1.1B, DINOv2 + Gram anchoring, 575K WSIs; model card only, no benchmark results yet) |

### Data updates

- PathoROB: added results for RudolfV-2, RudolfV-2-B and RudolfV-2-S (3 tasks each, from the RudolfV 2 preprint, footnoted like the other externally sourced rows); rankings recomputed across all 26 models; the benchmark's paper link now points to the Nature Communications publication
- CRoMa: H-optimus-0, H-optimus-1, Prov-GigaPath, GPFM and mSTAR were republished upstream under their authors' preprocessing recipes. The shared k moved on TCGA-4x4 (71 → 81) and Tolkach-ESCA (61 → 71), so RI and MaRI shift for every encoder on those two cohorts, and conf bacc was republished for all. Mean ranks also shift because Mettle (Slideflow Labs) joined the official panel; it is not listed on Histoboard
- CRoMa and PathoROB source hashes updated

### Features

- **CRoMa table**: CAMELYON and Charité data-overlap badges beside the TCGA one, from the per-cohort `exposed` flag CRoMa now publishes

---

## 2026-08-24

### Benchmarks added

| Benchmark | Tasks | Description |
|---|---|---|
| CRoMa (`croma`) | 3 | Cross-confounder robustness margin on PathoROB's three tile cohorts (Camelyon, TCGA-4x4, Tolkach-ESCA): a signed median margin reported next to its lower-tail severity (LTM10) |

### Models added

| Model ID | Name | Organization |
|---|---|---|
| `waiv_mascaret` | Mascaret | Waiv (ViT-g/14, 1.1B, robustness fine-tune of Midnight-12k) |
| `waiv_phaet` | Phaet | Waiv (ViT-L/16, 307M, robustness fine-tune of Phikon-v2) |
| `aignostics_rudolfv_2` | RudolfV-2 | Aignostics (ViT-g/8, 1.1B, DINOv2/DINOv3 + post-training, 300K+ WSIs) |
| `aignostics_rudolfv_2_b` | RudolfV-2-B | Aignostics (ViT-B/8, 86M, distilled) |
| `aignostics_rudolfv_2_s` | RudolfV-2-S | Aignostics (ViT-S/8, 22M, distilled) |
| `radboud_prost40m` | Prost40M | Radboud UMC (ViT-S/14, 22M, DINO, prostatectomy-only) |

### Features

- **CRoMa table**: multi-metric selector (CRoMa, LTM10, RI, MaRI, delta, F(0), support, bio bacc, conf bacc); default CRoMa cells pair the median margin with its tail underneath; Pareto-frontier and TCGA-exposure markers; sorted by the official mean rank
- Extended `Result` type with `CromaResult`; panel ranks and flags ride on a virtual `croma_aggregate` row, following the `pfm_densebench_avgrank` precedent
- **`scraper/update_croma_data.py`**: fetches the four committed CSVs from `clemsgrs/croma` and rewrites the CRoMa slice of `tasks.json`, `results.json` and `rankings.json`. Wired into the weekly monitor workflow
- **Monitor**: `cross_benchmark.csv` plus the three cohort CSVs added as watched data sources

### Notes

- CRoMa's natural-image control (DINOv2-B) is not ingested, consistent with the 2026-03-18 removal of generic vision baselines. Its slide-level PCaBiop cohort is also out of scope: a different roster that takes no part in the tile panel's ranks

---

## 2026-05-05

### Benchmarks added

| Benchmark | Tasks | Description |
|---|---|---|
| BC Survival (`bc_survival_gustafsson`) | 4 | Breast cancer survival prediction (RFS & PFS) across 3 Swedish cohorts (N=5,434), C-index with 95% bootstrap CI |

### Features

- **BC Survival table**: C-index with 95% bootstrap CI per task; sorted by average rank across all 4 settings
- **How Rankings Work** (About page): BC Survival entry added
- **Scaling Laws / Direct Comparison charts**: BC Survival benchmark added to dropdowns
- **Champion Board**: BC Survival podium added
- **Bug fix**: Github button on benchmark list and detail pages now only renders when `githubUrl` is present

---

## 2026-04-15

### Benchmarks added

| Benchmark | Tasks | Description |
|---|---|---|
| PFM-DenseBench (`pfm_densebench`) | 18 | Dense prediction benchmark: nuclear, tissue, and gland segmentation across 18 datasets |

### Models added

| Model ID | Name | Organization |
|---|---|---|
| `ai4pathology_pathorchestra` | PathOrchestra | AI4Pathology (ViT-L/16, 307M, DINOv2, 300K+ WSIs) |

### Features

- **PFM-DenseBench table**: multi-metric selector (9 metrics); default view shows mDICE Rank (avg rank ± SD across 5 adaptation methods); other metrics show avg value + 95% CI; inverted color scale (lower rank = greener)
- Extended `Result` type with optional `ciLower`/`ciUpper` fields for confidence interval display

---

## 2026-04-13

### Data updates

- Plismbench: added GenBio-PathFM results; rankings recomputed
- THUNDER: added GenBio-PathFM results; rankings recomputed

### Bug fixes

- THUNDER: tied models now receive a shared rank (previously each got the next sequential rank)

---

## 2026-04-05

### Models added

| Model ID | Name | Organization |
|---|---|---|
| `genbio_ai_genbio_pathfm` | GenBio-PathFM | GenBio AI (ViT-g/16, 1.1B, DINOv3 + JEPA, 177k+ WSIs) |

### Data updates

- PathoROB: added results for GenBio-PathFM and H-Optimus-1 (3 tasks each); source footnotes added for results from external preprints
- PathoROB rankings recomputed across all 23 models
- Stanford source hash updated

### Features

- **News page** (`/news`): chronological timeline of Histoboard updates (new models, benchmark refreshes, feature additions)

---

## 2026-03-18

### Models removed

The following models were removed because they lack public weights/paper, are non-pathology-specific baselines, or are duplicates of existing entries:

| Model ID | Name | Reason |
|---|---|---|
| `stanford_ibot_b16` | iBot ViT-B/16 | Generic vision baseline, not pathology-specific |
| `stanford_ibot_l16` | iBot ViT-L/16 | Generic vision baseline, not pathology-specific |
| `stanford_dino_b16` | DINO ViT-B/16 | Generic vision baseline, not pathology-specific |
| `stanford_dino_s16` | DINO ViT-S/16 | Generic vision baseline, not pathology-specific |
| `stanford_dinov2` | DINOv2 | Generic vision baseline, not pathology-specific |
| `stanford_blip_b16` | BLIP ViT-B/16 | Generic vision-language baseline |
| `stanford_beit3` | BEiT-3 ViT-L/16 | Generic vision baseline |
| `stanford_clip_b16` | CLIP ViT-B/16 | Generic vision-language baseline |
| `stanford_align_base` | ALIGN | Generic vision-language baseline |
| `stanford_beph` | BEPH | Removed from upstream Stanford dataset |
| `stanford_fusion` | Fusion | Removed from upstream Stanford dataset |
| `stamp_panakeia` | Panakeia | No public weights or paper |
| `thunder_clip_b32` | CLIP B32 | Generic vision-language baseline |
| `thunder_dinov2_b` | DINOv2 B | Generic vision baseline |
| `thunder_dinov3_b` | DINOv3 B | Generic vision baseline |
| `thunder_dinov3_l` | DINOv3 L | Generic vision baseline |
| `thunder_dinov3_s` | DINOv3 S | Generic vision baseline |
| `thunder_vit_b16` | ViT-B/16 | Generic vision baseline |
| `thunder_vit_l16` | ViT-L/16 | Generic vision baseline |

### Models merged (duplicate IDs resolved)

| Removed ID | Merged into | Reason |
|---|---|---|
| `pathorob_kangdino` | `lunit_vit_s_16` | Same model (Kang et al. CVPR 2023 uses Lunit ViT-S/16 weights) |
| `stamp_dinov2_sslpath` | `lunit_vit_s_8` | Same model |
| `stamp_kaiko` | `kaiko_ai_kaiko_vit_l_14` | Same model |

### Models renamed

| Old ID | New ID |
|---|---|
| `pathbench_chief` | `harvard_chief` |
| `pathorob_ciga` | `toronto_ciga` |
| `pathorob_rudolfv` | `aignostics_rudolfv` |
| `pathorob_retccl` | `sichuan_retccl` |
| `sichuan_university_ctranspath` | `sichuan_ctranspath` |
| `sichuan_university_patho_clip` | `sichuan_patho_clip` |
| `lunit_lunit_vit_s_16` | `lunit_vit_s_16` |
| `lunit_lunit_vit_s_8` | `lunit_vit_s_8` |

### Models added

| Model ID | Name |
|---|---|
| `lgai_exaone_path` | EXAONEPath |

### Data updates

- Stanford benchmark results updated from `benchmarking_updated_ncomm.csv` (Gevaert Lab, NComm)
- Rankings recomputed from scratch after all model removals/merges
