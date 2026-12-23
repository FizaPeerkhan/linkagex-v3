# Paper figures

These figures were generated from `evaluation/EVALUATION_REPORT.md` using `colab/linkagex_paper_figures.py`.

- `figure_01_provenance.png` — simplified flow distinguishing AI-assisted design rules from deterministic record generation and label assignment, followed by deterministic validation.
- `figure_02_protocol.png` — evaluation workflow and interpretation boundaries.
- `figure_03_retrieval.png` — Precision@10, Recall@10, and MRR for all seven retrieval strategies with query-bootstrap intervals.
- `figure_04_paired_differences.png` — paired strategy differences with query-bootstrap and campaign-cluster intervals.
- `figure_05_clustering.png` — geo and spatiotemporal DBSCAN precision, recall, F1, cluster counts, and noise counts for the 3,980-record frozen evaluation cohort.
- `figure_06_unjudged.png` — average unjudged and designated non-relevant items retrieved by strategy.

All figures are synthetic benchmark visualizations. Ground-truth fields are evaluation resources, unjudged pairs are not confirmed negatives, and proximity clusters are not campaign clusters.

## Reproduce

From the repository root, with the dependencies in `colab/requirements-figures.txt` installed:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -c "import sys; sys.path.insert(0, 'colab'); import linkagex_paper_figures as figures; results = figures.load_frozen_results('evaluation/EVALUATION_REPORT.md'); figures.generate_all(results, 'figures')"
```

The interactive version is `colab/LinkageX_Paper_Diagrams.ipynb`.
