# LinkageX V3 Colab workbench

This directory contains one Colab notebook and a shared analysis module for the seven LinkageX research tracks.

## Files

- `LinkageX_V3_Analysis.ipynb` — notebook with setup, seven analysis sections, and CSV export.
- `linkagex_analysis.py` — reusable loading, retrieval, clustering, similarity, victim-profile, and network functions.
- `requirements.txt` — core scientific Python dependencies for Colab or a local environment.

## Run in Google Colab

1. Open `LinkageX_V3_Analysis.ipynb` in Colab.
2. Upload `linkagex_analysis.py` and `LINKAGEX_MASTER_CASES_V3.csv` to the Colab file browser. The notebook looks in `/content` by default.
3. Optionally upload `LINKAGEX_SPATIOTEMPORAL_CLUSTERS_V3.csv`, `LINKAGEX_PAIRWISE_GROUND_TRUTH_V3.csv`, and `LINKAGEX_SPLITS_V3.csv`. The cluster file selects the evaluation cohort for the clustering demonstration; pairwise and split files are available for separate evaluation joins.
4. Run the cells in order. The notebook saves result tables under `linkagex_outputs` in the Colab working directory.

For a local notebook session, set `DATA_DIR` to the directory containing the CSVs. If the notebook is run from the repository root, the setup cell also finds `colab/linkagex_analysis.py` automatically.

The core dependencies are normally preinstalled in Colab. To install them explicitly:

```python
%pip install -r requirements.txt
```

The default semantic retrieval backend is TF-IDF and requires no model download. For neural semantic embeddings, install `sentence-transformers` separately and initialize:

```python
retriever = lx.HybridRetriever(
    master,
    semantic_model="sentence-transformers/all-MiniLM-L6-v2",
)
```

## Analysis map

| Notebook section | Shared module entry points |
| --- | --- |
| Similar complaint retrieval | `HybridRetriever`, `BM25Index` |
| Geographical and spatiotemporal clustering | `geographical_clustering`, `spatiotemporal_clustering`, `haversine_km` |
| Temporal similarity | `temporal_similarity` |
| Communication patterns | `communication_similarity`, `communication_pattern_summary` |
| Crime-category analysis | `crime_hierarchy_similarity`, `crime_category_summary` |
| Victim-profile analysis | `victim_profile_summary`, `victim_profile_association` |
| Identifier network | `build_identifier_network`, `identifier_network_communities` |

## Feature and ground-truth boundary

Retrieval, clustering, temporal, communication, crime, victim-profile, and network features come from the master complaint fields. Attacker identifier graphs use only the explicit attacker-associated fields; victim phone numbers and victim email addresses are never included. Ground-truth campaign, attack-pattern, cluster, pairwise, and split files are separate evaluation resources and are not retrieval or clustering features.

The hybrid retriever supports plain reciprocal rank fusion and an optional identifier-first cascade. Its default semantic signal is TF-IDF, which is a lexical semantic proxy rather than a neural embedding model.

## Research limitations

- The V3 data are synthetic and must not be presented as real-world crime statistics.
- Shared attacker identifiers are investigative evidence for review, not proof of common offender identity.
- Geo or spatiotemporal proximity clusters are not equivalent to campaign or investigative relationship clusters.
- Victim-profile tables and chi-square associations are descriptive. Without population or exposure denominators, they do not establish demographic vulnerability or causal risk.
- The notebook is an exploratory workbench; it does not replace the frozen evaluation protocol in `evaluation/`.

## Local validation

From the repository root:

```bash
python3 -m py_compile colab/linkagex_analysis.py
python3 -c "import json; json.load(open('colab/LinkageX_V3_Analysis.ipynb'))"
```
