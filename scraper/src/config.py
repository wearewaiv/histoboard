"""
Configuration for Histoboard benchmark data sources.

This module defines the data sources that are monitored for changes.
Each source has a unique ID, display name, URL, type, and optional
section identifier for markdown-based sources.

Source types:
- csv: Raw CSV file
- json: Raw JSON file
- readme/markdown: Markdown file with optional section extraction
- html: HTML page
- binary: Binary file (e.g., Excel) - stored as hex
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class DataSource:
    """Configuration for a single benchmark data source."""

    id: str
    """Unique identifier for the source (e.g., 'eva', 'pathbench')."""

    name: str
    """Human-readable display name."""

    url: str
    """URL to fetch the data from."""

    type: str
    """Source type: 'csv', 'json', 'readme', 'markdown', 'html', 'binary'."""

    section: Optional[str] = None
    """For markdown sources, the section anchor to extract (e.g., 'leaderboard')."""

    benchmark: Optional[str] = None
    """Benchmark the source belongs to, grouping its files in the weekly report.
    Defaults to `name`."""

    importer: Optional[str] = None
    """Script that imports the source automatically in the weekly run, if any.
    Without one, a change needs a manual update."""

    @property
    def benchmark_name(self) -> str:
        return self.benchmark or self.name


# =============================================================================
# Data Source Definitions
# =============================================================================

DATA_SOURCES: list[DataSource] = [
    # CSV-based benchmarks
    DataSource(
        id="eva",
        name="EVA Benchmark",
        url="https://raw.githubusercontent.com/kaiko-ai/eva/main/tools/data/leaderboards/pathology.csv",
        type="csv",
    ),
    DataSource(
        id="stanford",
        name="Stanford PathBench",
        url="https://raw.githubusercontent.com/gevaertlab/benchmarking-path-models/main/data/benchmarking_updated_ncomm.csv",
        type="csv",
    ),
    # CRoMa publishes its results as committed CSVs: cross_benchmark.csv holds
    # the panel ranks and the per-cohort margin/tail pairs, and the three cohort
    # files hold the diagnostics (RI, MaRI, F(0), support) shown per cell.
    DataSource(
        id="croma",
        benchmark="CRoMa",
        importer="update_croma_data.py",
        name="CRoMa",
        url="https://raw.githubusercontent.com/clemsgrs/croma/main/results/cross_benchmark.csv",
        type="csv",
    ),
    DataSource(
        id="croma_camelyon",
        benchmark="CRoMa",
        importer="update_croma_data.py",
        name="CRoMa (Camelyon cohort)",
        url="https://raw.githubusercontent.com/clemsgrs/croma/main/results/camelyon.csv",
        type="csv",
    ),
    DataSource(
        id="croma_tcga_4x4",
        benchmark="CRoMa",
        importer="update_croma_data.py",
        name="CRoMa (TCGA-4x4 cohort)",
        url="https://raw.githubusercontent.com/clemsgrs/croma/main/results/tcga-4x4.csv",
        type="csv",
    ),
    DataSource(
        id="croma_tolkach_esca",
        benchmark="CRoMa",
        importer="update_croma_data.py",
        name="CRoMa (Tolkach-ESCA cohort)",
        url="https://raw.githubusercontent.com/clemsgrs/croma/main/results/tolkach-esca.csv",
        type="csv",
    ),
    # JSON-based benchmarks
    DataSource(
        id="pathbench",
        name="PathBench",
        url="https://raw.githubusercontent.com/birkhoffkiki/PathBench/master/src/data/performance.json",
        type="json",
    ),
    # Markdown README-based benchmarks (with section extraction)
    DataSource(
        id="hest",
        name="HEST Benchmark",
        url="https://raw.githubusercontent.com/mahmoodlab/HEST/main/README.md",
        type="readme",
        section="hest-benchmark-results",
    ),
    DataSource(
        id="sinai",
        name="Sinai SSL Benchmark",
        url="https://raw.githubusercontent.com/sinai-computational-pathology/SSL_tile_benchmarks/main/README.md",
        type="readme",
        section="leaderboard",
    ),
    DataSource(
        id="pathorob",
        name="PathoROB",
        url="https://raw.githubusercontent.com/bifold-pathomics/PathoROB/main/README.md",
        type="readme",
        section="leaderboard-robustness-index",
    ),
    DataSource(
        id="plism",
        name="Plismbench",
        url="https://raw.githubusercontent.com/owkin/plism-benchmark/main/README.md",
        type="readme",
        section="benchmark",
    ),
    DataSource(
        id="thunder",
        name="THUNDER Benchmark",
        url="https://raw.githubusercontent.com/MICS-Lab/thunder/main/docs/leaderboards.md",
        type="markdown",
        section="up-to-date-rank-sum-leaderboard",
    ),
    # Watch the benchmark repository for a future official results release.
    # Model-paper evaluations (previously Atlas 2) are not eligible sources.
    DataSource(
        id="pathobench",
        name="Patho-Bench",
        url="https://raw.githubusercontent.com/mahmoodlab/Patho-Bench/main/README.md",
        type="readme",
    ),
    # Explicit original-benchmark-publication exception, confirmed by the owner.
    DataSource(
        id="bc_survival_gustafsson",
        name="BC Survival Benchmark",
        url="https://arxiv.org/html/2604.24679",
        type="html",
    ),
    DataSource(
        id="pfm_densebench",
        name="PFM-DenseBench aggregate ranks",
        benchmark="PFM-DenseBench",
        importer="update_pfm_densebench_data.py",
        url="https://raw.githubusercontent.com/M4A1TasteGood/PFM-DenseBench/main/data_computed/stats.json",
        type="json",
    ),
    *[
        DataSource(
            id=f"pfm_densebench_{method}",
            name=f"PFM-DenseBench ({method})",
            url=f"https://raw.githubusercontent.com/M4A1TasteGood/PFM-DenseBench/main/Data/{method}.json",
            type="json",
            benchmark="PFM-DenseBench",
            importer="update_pfm_densebench_data.py",
        )
        for method in ("cnn", "dora", "frozen", "lora", "transformer")
    ],
    # Sepia renders its leaderboard from these files. The JSON ones are stored
    # in Git LFS, so they are read through the media host (the raw host would
    # serve the LFS pointer). `update_sepia_data.py` imports all five: the
    # first four make the main board, her2_robustness.csv the HER2
    # cross-scanner robustness board.
    *[
        DataSource(
            id=f"sepia_{name}",
            name=f"Sepia ({name}.json)",
            url=f"https://media.githubusercontent.com/media/wearewaiv/sepia/main/docs/leaderboard/data/{name}.json",
            type="json",
            benchmark="Sepia",
            importer="update_sepia_data.py",
        )
        for name in ("models", "datasets", "results")
    ],
    DataSource(
        id="sepia_test_intervals",
        name="Sepia (test_intervals.csv)",
        url="https://raw.githubusercontent.com/wearewaiv/sepia/main/docs/leaderboard/data/test_intervals.csv",
        type="csv",
        benchmark="Sepia",
        importer="update_sepia_data.py",
    ),
    DataSource(
        id="sepia_her2_robustness",
        name="Sepia HER2 Robustness (her2_robustness.csv)",
        url="https://raw.githubusercontent.com/wearewaiv/sepia/main/docs/leaderboard/data/her2_robustness.csv",
        type="csv",
        benchmark="Sepia HER2 Robustness",
        importer="update_sepia_data.py",
    ),
    # Binary file benchmarks
    DataSource(
        id="stamp",
        name="STAMP Benchmark",
        url="https://static-content.springer.com/esm/art%3A10.1038%2Fs41551-025-01516-3/MediaObjects/41551_2025_1516_MOESM5_ESM.xlsx",
        type="binary",
    ),
]

# Create a lookup dict for easy access by ID
DATA_SOURCES_BY_ID: dict[str, DataSource] = {source.id: source for source in DATA_SOURCES}
