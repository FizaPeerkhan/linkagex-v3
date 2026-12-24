# LinkageX V3 exploratory Colab workbench

This directory contains the exploratory analysis workbench, a standalone complaint-ID viewer, a shared analysis module, focused tests, and dependency documentation for LinkageX research tracks.

**Evaluation status:** every notebook output is exploratory. The notebooks do not replace or modify the frozen evaluated baseline in `evaluation/EVALUATION_REPORT.md`. Full-corpus retrieval and network analysis are transductive demonstrations, not benchmark evaluations; the complaint-ID viewer only replays the frozen ranking for inspection.

## Files

- `LinkageX_V3_Analysis.ipynb` — notebook with setup, seven exploratory analysis sections, a separate evaluation-only join, and overwrite-safe CSV export.
- `LinkageX_Complaint_Explanation.ipynb` — standalone complaint-ID viewer for an exploratory replay of the frozen identifier→BM25 cascade.
- `linkagex_analysis.py` — reusable loading, retrieval, clustering, similarity, victim-profile, network, cascade-explanation, and export functions.
- `test_linkagex_analysis.py` — focused `unittest` coverage for methodological and implementation corrections.
- `requirements.txt` — core scientific Python dependencies for Colab or a local environment.

## Run in Google Colab

1. Open `LinkageX_V3_Analysis.ipynb` in Colab.
2. Upload `linkagex_analysis.py` and `LINKAGEX_MASTER_CASES_V3.csv` to the Colab file browser. The notebook looks in `/content` by default.
3. Optionally upload `LINKAGEX_SPATIOTEMPORAL_CLUSTERS_V3.csv` only for the separate evaluation-only join after clustering. It is never used to select clustering inputs or construct features. Pairwise and split files are not used by this notebook and remain resources for a separate leakage-aware evaluation.
4. Run the cells in order. The notebook writes new exploratory tables under `linkagex_outputs` in the Colab working directory.

For a local notebook session, set `DATA_DIR` to the directory containing the CSVs. If the notebook is run from the repository root, the setup cell also finds `colab/linkagex_analysis.py` automatically.

## Complaint-ID explanation viewer

Open `LinkageX_Complaint_Explanation.ipynb` and set `QUERY_ID` in the input cell (the default is `LXM-0014`). The viewer loads only `LINKAGEX_MASTER_CASES_V3.csv`; it does not read pairwise, split, cluster, or other annotation files. Before constructing the retriever, `select_viewer_input_columns` applies an explicit input-column allowlist and removes ground-truth and annotation columns. The viewer displays each candidate's cascade reason, shared identifier and text evidence, complaint text, and separately labelled context. The context is not used by the cascade.

This viewer is an exploratory replay of the frozen cascade ranking, not a new benchmark evaluation. It does not write or modify frozen datasets or evaluation outputs.

The core dependencies are normally preinstalled in Colab. To install them explicitly:

```python
%pip install -r requirements.txt
```

## Analysis map and limitations

| Notebook section | Shared module entry points | Interpretation boundary |
| --- | --- | --- |
| Similar complaint retrieval | `HybridRetriever`, `BM25Index` | Exploratory full-corpus demonstration only; no relevance metrics, split evaluation, or baseline comparison |
| Complaint-ID explanation viewer | `cascade_identifier_bm25`, `explain_cascade`, `explain_complaint` | Exploratory replay of the frozen identifier→BM25 ranking; context fields are not cascade inputs |
| Geographical and spatiotemporal clustering | `geographical_clustering`, `spatiotemporal_clustering`, `haversine_km`, `count_clusters` | All eligible master complaints; approximate coordinates and illustrative parameters; predicted clusters are not campaigns |
| Temporal similarity | `temporal_similarity` | Absolute elapsed times and an exploratory window score, not a validated linkage score |
| Communication patterns | `communication_similarity`, `communication_pattern_summary` | Descriptive multi-label channel comparisons, not evaluated relationship labels |
| Crime-category analysis | `crime_hierarchy_similarity`, `crime_category_summary` | Exact-match features and descriptive counts; missing taxonomy values remain a limitation |
| Victim-profile analysis | `victim_profile_summary`, `victim_profile_association` | Victim demographics/geography and row-normalized descriptive distributions only; no vulnerability inference |
| Identifier network | `build_identifier_network`, `identifier_network_communities` | Exploratory graph groups with explicit coverage; communities do not establish campaigns or offenders |

## Retrieval and identifier policy

In `LinkageX_V3_Analysis.ipynb`, RRF and the identifier-first cascade are separate **experimental alternatives**, not a selected final numerical score-fusion strategy. The notebook displays both without performance claims and does not claim superiority over the frozen identifier→BM25 cascade.

`LinkageX_Complaint_Explanation.ipynb` is different: it replays the frozen identifier→BM25 cascade itself for inspection. Its `identifier_match` and `bm25_fill` reasons describe that replay, while the separate context fields remain outside the cascade. Neither notebook turns this exploratory display into a benchmark evaluation.

Shared identifier evidence reports `query_fields` and `candidate_fields` separately, using only the fields present on each complaint rather than corpus-wide field provenance.

The behavioural signal is an exploratory, uncalibrated heuristic: **tag overlap + modus-operandi Jaccard similarity + exact deception-method match**. It is not a selected final weighting strategy or a benchmark-evaluated score.

The exploratory identifier policy uses raw values from every `ATTACKER_FIELDS` column, including `attacker_ifsc_codes` and `other_attacker_identifiers`. It differs from the frozen pairwise annotation derivation rules, which use a restricted identifier set and special URL/domain handling. It is **not annotation-aligned**. Do not evaluate it against the frozen pairwise labels or compare it with the frozen cascade without a separately designed and validated protocol.

Victim phone numbers and victim email addresses are never included in identifier retrieval or network features.

## Semantic backends

The default backend is `TfidfVectorizer` with lowercase text, 1–2 gram features, `min_df=1`, and `max_features=50000`. It is a lexical semantic proxy, not a neural semantic model or an evaluated semantic retrieval method.

For an optional neural backend, install `sentence-transformers` separately and initialize, for example:

```python
retriever = lx.HybridRetriever(
    master,
    semantic_model="sentence-transformers/all-MiniLM-L6-v2",
)
```

The example model is not version-pinned or evaluated by this workbench. For reproducible use, record `sklearn.__version__`, `sentence_transformers.__version__`, and the exact model revision or hub snapshot hash, and validate language and domain fit. Dense embedding rankings retain negative and zero cosine similarities; sparse TF-IDF retains positive-overlap candidates.

## Clustering and network reporting

Clustering operates on all eligible master complaints independently of ground truth. Geo-only clustering requires valid coordinates but not timestamps; ST-DBSCAN additionally requires valid timestamps. The 50 km radius, seven-day window, and `min_samples=3` are illustrative choices, not tuned settings. Parameter sensitivity has not been evaluated, and approximate city-level coordinates limit interpretation.

Ground-truth cluster IDs are joined only in a separate evaluation-only notebook cell after clustering. That join is not a new benchmark evaluation. `count_clusters` excludes the DBSCAN noise label `-1`.

The identifier network uses `min_identifier_occurrences=2` by default, so singleton identifiers and complaints without retained identifiers are excluded. The notebook reports complaint coverage. `community_size` counts complaints only. Louvain uses seed 42 when available, with a greedy fallback; communities are exploratory graph groups, not campaigns or offenders.

## Feature, annotation, and synthetic-data boundaries

Retrieval, clustering, temporal, communication, crime, victim-profile, and network features come from master complaint fields. Ground-truth campaign, attack-pattern, cluster, pairwise, and split files are separate evaluation resources and are not model features.

V3 relationship labels are deterministic derivations from master fields. Identifier, behavioural, communication, crime, temporal, and geographical analysis signals therefore overlap with annotation rules. These outputs partly inspect those rules and are not independent evidence of discovering unknown investigative relationships or real-world effectiveness.

The V3 data are synthetic, include donor-template reuse and deterministic annotations, and have no human review or manual annotation yet. V2 baseline provenance is undocumented. Victim associations are row-normalized descriptive distributions only: without population or exposure denominators, they do not establish vulnerability, susceptibility, or causal risk. Network communities do not establish campaigns or offenders.

## Export safety

`write_exploratory_outputs` refuses to overwrite an existing export, refuses directory traversal in filenames, and rejects frozen dataset and merged evaluation filenames. Export names are prefixed with `exploratory_` to keep them distinct from frozen outputs.

## Tests

From the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s colab -p 'test_*.py' -v
python3 -c "import json; [json.load(open(path)) for path in ['colab/LinkageX_V3_Analysis.ipynb', 'colab/LinkageX_Complaint_Explanation.ipynb']]"
```

The tests use synthetic in-memory frames and temporary directories; they do not modify frozen datasets or merged evaluation outputs.
