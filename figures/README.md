# Paper figures

These figures were generated from `evaluation/EVALUATION_REPORT.md` using `colab/linkagex_paper_figures.py`. They are designed for a 6.5-inch paper width with at least 8 pt effective text.

## Main paper

- `figure_01_provenance.png` — **Figure 1 — Dataset construction and validation:** AI-assisted design rules are distinguished from deterministic record generation and label assignment, followed by deterministic validation. No human review or manual annotation has been performed.
- `figure_02_protocol.png` — **Figure 2 — Evaluation and interpretation boundaries:** complaint-level features, retrieval strategies, metrics, and bootstrap evaluation are distinguished from identifier association, designed relationship, and investigative conclusion. Investigative conclusions are not established by this benchmark.
- `figure_03_retrieval.png` — **Figure 3 — Retrieval performance:** The identifier-to-BM25 cascade achieved the highest mean Precision@10, Recall@10, and MRR among the evaluated retrieval strategies on the LinkageX V3 synthetic benchmark. Bars show means with query-bootstrap 95% intervals for 643 evaluated queries.
- `figure_04_paired_differences.png` — **Figure 4 — Paired strategy differences:** Paired improvements of the identifier-to-BM25 cascade over the identifier-only baseline were positive across all three retrieval metrics, with confidence intervals excluding zero under both query-level and campaign-cluster bootstrap procedures.

## Supplementary

- `figure_05_clustering.png` — **Supplementary Figure 5 — Spatiotemporal clustering:** Geo and ST-DBSCAN pairwise precision, recall, and F1 for the 3,980-record frozen evaluation cohort, with predicted cluster and noise counts. Both approaches exhibit substantial over-merging; proximity clusters are not campaign clusters.
- `figure_06_unjudged.png` — **Supplementary Figure 6 — Incomplete annotation:** Average unjudged and designated non-relevant items retrieved by strategy. Unjudged items are not confirmed negatives; fixed-denominator Precision@10 gives them no relevance credit.

All figures are synthetic benchmark visualizations. Ground-truth fields are evaluation resources, unjudged pairs are not confirmed negatives, and proximity clusters are not campaign clusters.

## Reproduce

From the repository root, with the dependencies in `colab/requirements-figures.txt` installed:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -c "import sys; sys.path.insert(0, 'colab'); import linkagex_paper_figures as figures; results = figures.load_frozen_results('evaluation/EVALUATION_REPORT.md'); figures.generate_all(results, 'figures')"
```

The interactive version is `colab/LinkageX_Paper_Diagrams.ipynb`.
