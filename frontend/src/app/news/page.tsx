/**
 * News Page (/news)
 *
 * Chronological log of Histoboard updates: new models, benchmark refreshes,
 * feature additions, and data corrections.
 */

import Link from "next/link";
import { ExternalLink } from "lucide-react";

interface NewsItem {
  date: string;
  entries: {
    text: string;
    links?: { label: string; href: string; suffix?: string }[];
  }[];
}

const NEWS: NewsItem[] = [
  {
    date: "2026-12-21",
    entries: [
      {
        text: "Updated Sepia and Sepia HER2 Robustness: Mettle 1.5 (Slideflow Labs) replaces the Mettle 1 pre-release on both official boards. It ranks 10th on Sepia (mean rank 11.18) and 3rd on Sepia HER2 Robustness (mean rank 5.25). Other models' scores are unchanged; their mean ranks shift slightly. Check the leaderboards on",
        links: [
          { label: "Sepia", href: "/benchmarks/sepia", suffix: " and" },
          { label: "Sepia HER2 Robustness", href: "/benchmarks/sepia_her2_robustness" },
        ],
      },
    ],
  },
  {
    date: "2026-12-15",
    entries: [
      {
        text: "Added Sepia (Waiv), an immunohistochemistry benchmark: 22 foundation models on 22 evaluation columns across seven task families, from cell detection and segmentation to slide-level clinical endpoints, each score with its 95% bootstrap confidence interval. Results are imported from the official Sepia repository and ordered by its mean rank. Check the leaderboard on",
        links: [
          { label: "Sepia", href: "/benchmarks/sepia" },
        ],
      },
      {
        text: "Added Sepia HER2 Robustness, Sepia's cross-scanner robustness board, as a separate robustness benchmark: 22 models on TUM-HER2-TwoScans, a paired dataset from the Schüffler Lab (Technical University of Munich) of 200 HER2 slides scanned on two Leica scanners (GT450 and AT2), ranked on HER2 grading on each scanner, agreement between the two predictions, and tile retrieval across scanners. Check the leaderboard on",
        links: [
          { label: "Sepia HER2 Robustness", href: "/benchmarks/sepia_her2_robustness" },
        ],
      },
      {
        text: "Added Squall (Waiv) and Pathryoshka-B (Technical University of Munich), both evaluated on Sepia. Nemo-Open, StainNet-Base and OMNI-L receive their first benchmark results. Check the models on",
        links: [
          { label: "Squall", href: "/models/waiv_squall", suffix: " and" },
          { label: "Pathryoshka-B", href: "/models/tum_pathryoshka_b" },
        ],
      },
      {
        text: "Updated THUNDER with Mettle 1.5 (Slideflow Labs), newly listed on the official leaderboard with a rank sum of 49 (7th). Check the leaderboard on",
        links: [
          { label: "THUNDER", href: "/benchmarks/thunder" },
        ],
      },
    ],
  },
  {
    date: "2026-12-02",
    entries: [
      { text: "Applied pathology-only model scope across every benchmark, ranking and scaling plot. Removed ImageNet ResNet50 from HKUST PathBench, Sinai SSL, HEST and BC Survival (264 scores), and from the catalog. Pathology-trained ResNet encoders remain included." },
      { text: "Audited all 13 benchmark sources. Results now follow official benchmark repositories; removed author-run additions and the separate study tables. BC Survival uses its original benchmark paper, and STAMP uses the benchmark authors’ published source data." },
      { text: "Refreshed EVA, HEST, PathoROB, THUNDER and CRoMa from their official sources. Added HEST’s GenBio-PathFM row. PathoROB now officially includes Mettle 1.5 (mean robustness index 0.931); Mettle 1 remains limited to CRoMa. Removed RudolfV-2 EVA/HEST scores and all Mettle HEST scores." },
      { text: "Corrected the HEST and PFM-DenseBench source links and added BC Survival’s paper Source button. Withheld Patho-Bench’s Atlas 2 model-paper results pending an official repository results release. Every benchmark page now shows its source check date and provenance." },
      { text: "Benchmark tables now retain the source’s rounding or show up to four decimal places, including confidence intervals. THUNDER calibration is shown as decimal ECE (0.XXX)." },
    ],
  },
  {
  "date": "2026-12-01",
  "entries": [
    {
      "text": "Added eight SPECTRA-adapted encoders, with released checkpoints distinguished from research variants and OpenMidnight 1.0 kept separate from 1.1:",
      "links": [
        {
          "label": "Phikon-v2-SPECTRA",
          "href": "/models/medarc_spectra_phikon_v2"
        },
        {
          "label": "Midnight-12k-SPECTRA",
          "href": "/models/medarc_spectra_midnight_12k"
        },
        {
          "label": "Virchow2-SPECTRA",
          "href": "/models/medarc_spectra_virchow2"
        },
        {
          "label": "H-optimus-0-SPECTRA",
          "href": "/models/medarc_spectra_h_optimus_0"
        },
        {
          "label": "UNI2-h-SPECTRA",
          "href": "/models/medarc_spectra_uni2_h"
        },
        {
          "label": "Virchow-SPECTRA",
          "href": "/models/medarc_spectra_virchow"
        },
        {
          "label": "OpenMidnight 1.0-SPECTRA",
          "href": "/models/medarc_spectra_openmidnight_1_0"
        },
        {
          "label": "OpenMidnight 1.1-SPECTRA",
          "href": "/models/medarc_spectra_openmidnight_1_1"
        }
      ]
    },
    {
      "text": "Added Mettle 1 and Mettle 1.5 from Slideflow Labs, with separate checkpoint evidence and CRoMa results:",
      "links": [
        {
          "label": "Mettle 1",
          "href": "/models/slideflow_mettle_1"
        },
        {
          "label": "Mettle 1.5",
          "href": "/models/slideflow_mettle_1_5"
        }
      ]
    },
    {
      "text": "Added the OMNI family. Current nine-teacher releases are distinguished from the paper’s ten-teacher models; OMNI-L is identified as a research checkpoint. Scores await official benchmark coverage:",
      "links": [
        {
          "label": "OMNI-T",
          "href": "/models/prism_omni_tiny"
        },
        {
          "label": "OMNI-S",
          "href": "/models/prism_omni_small"
        },
        {
          "label": "OMNI-B",
          "href": "/models/prism_omni_base"
        },
        {
          "label": "OMNI-L",
          "href": "/models/prism_omni_large"
        }
      ]
    },
    {
      "text": "Added Nemo-Open as a specialized, fine-tuned UNI2-h foundation encoder, excluding detector heads. No matched benchmark scores are inferred:",
      "links": [
        {
          "label": "Nemo-Open",
          "href": "/models/octopath_nemo_open"
        }
      ]
    },
    {
      "text": "Expanded the tile-encoder catalog with OpenMidnight 1.1, Path Foundation, BEPH, PathoDuet HE and IHC, PathDino, StainNet-Base and GigaPath-Flash’s tile encoder:",
      "links": [
        {
          "label": "OpenMidnight 1.1",
          "href": "/models/medarc_openmidnight_1_1"
        },
        {
          "label": "Path Foundation",
          "href": "/models/google_path_foundation"
        },
        {
          "label": "BEPH",
          "href": "/models/zhang_beph"
        },
        {
          "label": "PathoDuet-HE",
          "href": "/models/openmedlab_pathoduet_he"
        },
        {
          "label": "PathoDuet-IHC",
          "href": "/models/openmedlab_pathoduet_ihc"
        },
        {
          "label": "PathDino",
          "href": "/models/kimia_pathdino"
        },
        {
          "label": "StainNet-Base",
          "href": "/models/hust_stainnet_base"
        },
        {
          "label": "GigaPath-Flash (tile encoder)",
          "href": "/models/microsoft_gigapath_flash_tile"
        }
      ]
    },
    {
      "text": "Updated the RudolfV-2 family’s metadata and retained its official PathoROB and CRoMa coverage:",
      "links": [
        {
          "label": "RudolfV-2",
          "href": "/models/aignostics_rudolfv_2"
        },
        {
          "label": "RudolfV-2-B",
          "href": "/models/aignostics_rudolfv_2_b"
        },
        {
          "label": "RudolfV-2-S",
          "href": "/models/aignostics_rudolfv_2_s"
        }
      ]
    },
    {
      "text": "Refreshed official benchmark results with source annotations. Model-paper evaluations do not supply additional rows. Partial panels and benchmark-informed selection are identified explicitly:",
      "links": [
        {
          "label": "THUNDER",
          "href": "/benchmarks/thunder"
        },
        {
          "label": "CRoMa",
          "href": "/benchmarks/croma"
        },
        {
          "label": "HEST",
          "href": "/benchmarks/hest"
        },
        {
          "label": "EVA",
          "href": "/benchmarks/eva"
        },
        {
          "label": "PathoROB",
          "href": "/benchmarks/pathorob"
        },
        {
          "label": "Plismbench",
          "href": "/benchmarks/plism"
        },
        {
          "label": "Patho-Bench",
          "href": "/benchmarks/pathobench"
        }
      ]
    },
    {
      "text": "Introduced a refreshed Waiv-palette design, responsive navigation and rebuilt scaling plots. Model names are connected to their points without overlapping labels; both plots show a linear fit and R² by default, with search, model selection, log-size controls and CSV export. Calculations now respect metric direction, complete benchmark coverage and equal benchmark weighting:",
      "links": [
        {
          "label": "Explore the leaderboard",
          "href": "/leaderboard"
        }
      ]
    },
    {
      "text": "Added a link on the Models page to a broader overview of pathology foundation models:",
      "links": [
        {
          "label": "Pathology Foundation Models catalog",
          "href": "https://pathologyfms.github.io/"
        }
      ]
    }
  ]
},
  {
    date: "2026-10-15",
    entries: [
      {
        text: "Updated PathoROB with the RudolfV-2 family (Aignostics), using results from the RudolfV 2 preprint. PathoROB itself is now published in Nature Communications. Check latest results for",
        links: [
          { label: "PathoROB", href: "/benchmarks/pathorob" },
        ],
      },
      {
        text: "Refreshed CRoMa: five encoders were re-scored under their authors' preprocessing recipes, and CAMELYON and Charité data-overlap badges now sit beside the TCGA one. Check the benchmark on",
        links: [
          { label: "CRoMa", href: "/benchmarks/croma" },
        ],
      },
      {
        text: "Added HERO (Caris Life Sciences) to the Models catalogue (ViT-G/14, 1.1B params, trained with DINOv2 + Gram anchoring on 575K WSIs). Check it on",
        links: [
          { label: "the Models page", href: "/models/caris_hero" },
        ],
      },
    ],
  },
  {
    date: "2026-08-24",
    entries: [
      {
        text: "Added CRoMa (Grisi et al., 2026, arXiv:2607.25497), a confounder-robustness benchmark building on PathoROB: it scores 25 pathology encoders on the same three tile cohorts with a signed margin (CRoMa) reported next to its lower-tail severity (LTM\u2081\u2080), so a strong median margin no longer hides a brittle tail. Also added the RudolfV-2 family (Aignostics), Mascaret and Phaet (Waiv) and Prost40M (Radboud UMC) to the Models catalogue. Check the benchmark on",
        links: [
          { label: "CRoMa", href: "/benchmarks/croma" },
        ],
      },
    ],
  },
  {
    date: "2026-05-05",
    entries: [
      {
        text: "Added the BC Survival Benchmark (Gustafsson et al., 2026, arXiv:2604.24679), evaluating 13 pathology foundation models on breast cancer survival prediction (RFS & PFS) across 3 independent Swedish cohorts (N=5,434 patients). Results were extracted from Table 1 of the benchmark paper. C-index values with 95% bootstrap confidence intervals are shown. Check the benchmark on",
        links: [
          { label: "BC Survival", href: "/benchmarks/bc_survival_gustafsson" },
        ],
      },
    ],
  },
  {
    date: "2026-04-15",
    entries: [
      {
        text: "Added PFM-DenseBench, a dense prediction benchmark evaluating 17 pathology foundation models across 18 segmentation datasets (nuclear, tissue, and gland segmentation). Also added PathOrchestra (AI4Pathology) to the Models catalogue. Check the benchmark on",
        links: [
          { label: "PFM-DenseBench", href: "/benchmarks/pfm_densebench", suffix: " and the model on" },
          { label: "the Models page", href: "/models/ai4pathology_pathorchestra" },
        ],
      },
    ],
  },
  {
    date: "2026-04-13",
    entries: [
      {
        text: "Updated Plismbench and THUNDER benchmark results with GenBio-PathFM. Check latest results for",
        links: [
          { label: "Plismbench", href: "/benchmarks/plism", suffix: " and" },
          { label: "THUNDER", href: "/benchmarks/thunder" },
        ],
      },
    ],
  },
  {
    date: "2026-04-05",
    entries: [
      {
        text: "Updated PathoROB benchmark results with two new models: H-Optimus-1 and GenBio-PathFM. Check latest results for",
        links: [
          { label: "PathoROB", href: "/benchmarks/pathorob" },
        ],
      },
      {
        text: "Added GenBio-PathFM to the Models catalogue (ViT-g/16, 1.1B params, trained with DinoV3 + JEPA on 177k+ WSIs). Check it on",
        links: [
          { label: "the Models page", href: "/models/genbio_ai_genbio_pathfm" },
        ],
      },
    ],
  },
];

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone: "UTC",
  });
}

function isExternal(href: string): boolean {
  return href.startsWith("http");
}

export default function NewsPage() {
  return (
    <div className="container mx-auto px-4 py-10 max-w-3xl">
      <h1 className="text-3xl font-bold mb-2">News</h1>
      <p className="text-muted-foreground mb-10">
        Latest updates to Histoboard — new models, benchmark refreshes, and feature additions.
      </p>

      <ol className="relative border-l border-border ml-3">
        {NEWS.map((item) => (
          <li key={item.date} className="mb-10 ml-6">
            {/* Timeline dot */}
            <span className="absolute -left-[9px] mt-1.5 h-4 w-4 rounded-full border-2 border-background bg-hematoxylin-500" />

            <time className="mb-2 block text-sm font-semibold text-hematoxylin-600">
              {formatDate(item.date)}
            </time>

            <div className="rounded-lg border bg-card p-4 shadow-sm">
              <ul className="list-disc list-inside space-y-2">
                {item.entries.map((entry, i) => (
                  <li key={i} className="text-sm text-foreground leading-relaxed">
                    {entry.text}
                    {entry.links && entry.links.length > 0 && (
                      <span className="ml-1 inline-flex flex-wrap gap-1">
                        {entry.links.map((link) =>
                          isExternal(link.href) ? (
                            <span key={link.href} className="inline-flex items-center gap-0.5">
                              <a
                                href={link.href}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-0.5 text-primary hover:underline"
                              >
                                {link.label}
                                <ExternalLink className="h-3 w-3" />
                              </a>
                              {link.suffix}
                            </span>
                          ) : (
                            <span key={link.href} className="inline-flex items-center gap-0.5">
                              <Link
                                href={link.href}
                                className="text-primary hover:underline"
                              >
                                {link.label}
                              </Link>
                              {link.suffix}
                            </span>
                          )
                        )}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
