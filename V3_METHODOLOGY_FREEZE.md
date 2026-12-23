# LinkageX V3 — Methodology Freeze

**Status:** Frozen implementation baseline for research-paper preparation.

**Implementation baseline:** `f0eaeb4acaaef3ed17be81a4e61009ac808017b3` (PR #7 merge).

**Scope:** methodology, provenance, evaluation boundaries, and claims only. This document does not change code, datasets, evaluation outputs, or the Colab workbench.

## 1. Frozen scope and artifacts

- **V2 baseline:** 1,020 user-provided complaints with 56 original columns. Its original generation method is undocumented.
- **V3 master:** 5,000 complaints × 69 columns: 58 preserved columns plus 11 added feature fields. The original 1,020 rows are preserved; new complaints are `LXM-1021`–`LXM-5000`.
- The V3 CSV deliverables are the authoritative frozen dataset artifacts. Intermediate XLSX files remain unchanged.
- A separate 20,000-record/50-column dataset is not present in this repository and is outside this freeze.

### Dataset artifacts

| File | Frozen contents | SHA-256 |
|---|---|---|
| `LINKAGEX_MASTER_CASES_V3.csv` | 5,000 rows × 69 columns | `616baa2405bbd66b63eec60821c02fa8bb1e97af43bd6cb96305d013d67a2776` |
| `LINKAGEX_PAIRWISE_GROUND_TRUTH_V3.csv` | 8,219 pairs × 21 columns | `af22c7b1d4cfbe59d12d41aad1b2c8bf1c89676250545e5196cab851857b747c` |
| `LINKAGEX_CAMPAIGN_GROUND_TRUTH_V3.csv` | 5,000 rows × 4 columns | `309d8d05141c3b145c6710a882fcde604bcb29b88a5e0ebfef0cbabe5842b5ee` |
| `LINKAGEX_SPATIOTEMPORAL_CLUSTERS_V3.csv` | 3,980 rows × 6 columns; 480 clusters | `effd575c4af247895fea820d9ad9f59d228ea53e6b3338edb5f77530099e708a` |
| `LINKAGEX_ATTACK_PATTERN_GROUND_TRUTH_V3.csv` | 4,960 rows × 3 columns; 13 patterns | `135f583ecf3f9b24eee28dbbfacb9be99967ff9ba3df8ee8e84dc2c83594f18d` |
| `LINKAGEX_SPLITS_V3.csv` | 5,000 rows × 4 columns; 3,500/750/750 train/validation/test | `e1e951a744e53163bdc3335d1d2c2b757b04b971b281694f8b3ce9f6e6bb0700` |

### Evaluation artifacts

| File | Frozen contents | SHA-256 |
|---|---|---|
| `evaluation/run_evaluation.py` | Frozen baseline evaluation pipeline | `00a9a4d1abc05a5b9d73a5cf00753b28562d15348d7d2d99c2840453fd462c1a` |
| `evaluation/EVALUATION_REPORT.md` | Frozen evaluation report | `8adcc1f359872d36c3e42966abf417573d2a21bb7f73c7d45db1d72cd5580308` |
| `evaluation/retrieval_metrics_by_query.csv` | 4,501 rows × 10 columns | `b48e789537dd34ccabcbacc32ef2ee40961f276751be54f5aa46cf8d496efca4` |
| `evaluation/clustering_assignments.csv` | 3,980 rows × 4 columns | `050e90bc6b86567b9603dfaf717698f2b354355994b365ad6d639d50b97e7401` |

Hashes were computed from the files at the implementation baseline above. The Git commit provides the complete repository-tree reference.

## 2. Provenance and dataset limitations

- All V3 records are **synthetic** and must not be presented as real-world crime statistics.
- For the 3,980 new V3 complaints, Mistral AI designed the donor-based generation and labelling rules; deterministic code produced the records and assigned the labels. No free-form AI text was generated per record.
- V2 baseline provenance is undocumented. V3 has deterministic validation but **no human review or manual annotation yet**. The master fields `reported_digital_identifiers` and `psychological_manipulation_tactics` are empty; the pairwise ground-truth relationship labels are populated through deterministic rules.
- New narratives reuse donor templates. Identifier values are synthetic, coordinates are approximate city-level values, and language coverage is English and Hinglish only.
- `reported_vulnerability_factors` is `NOT_REPORTED` for all 5,000 rows. No demographic vulnerability labels were generated.
- The frozen dataset report records preservation of the original 1,020 rows in all 58 preserved columns and the dataset validation checks described there.

## 3. Research objectives and analytical separation

LinkageX supports four related but distinct applications:

1. Potentially related complaint retrieval.
2. Spatiotemporal incident clustering.
3. Victim-profile and targeting analysis.
4. Explainable investigative support.

These applications must not share one undifferentiated similarity score:

| Application | Frozen analytical boundary |
|---|---|
| Complaint retrieval | Identifier evidence is primary; BM25, semantic, behavioural, and communication signals are separate or explicitly experimental inputs. |
| Geographical/spatiotemporal clustering | Haversine distance and DBSCAN; ST-DBSCAN adds an absolute time window. Narrative similarity is not required. |
| Temporal similarity | Absolute time differences and explicitly defined time-window scoring. |
| Communication analysis | Multi-label channel overlap and sequence comparisons. |
| Crime-category analysis | Category/subcategory/NCRB-head matching with missing-value handling. |
| Victim-profile analysis | Group-wise descriptive counts and distributions only. |
| Identifier network | Complaint–attacker-identifier graph and exploratory community detection. |

Digital identifiers are the primary evidence dimension for complaint linkage. Behavioural, communication, crime-category, and spatiotemporal signals are supporting dimensions. No **new** final numerical score-fusion strategy is selected by this freeze; the frozen baseline’s existing RRF comparator remains a reported baseline strategy, while workbench RRF and identifier-first remain exploratory alternatives.

## 4. Ground-truth and evaluation boundary

- Campaign IDs, attack-pattern IDs, cluster IDs, pairwise labels, and other ground-truth fields are evaluation resources, **never model features**.
- Retrieval relevance labels are exactly `RELATED_BY_DESIGN`, `IDENTIFIER_ASSOCIATED`, and `BEHAVIOURALLY_SIMILAR`.
- `NO_DIRECT_LINKAGE` and `NON_CYBERCRIME_HARD_NEGATIVE` are designated non-relevant labels under the synthetic benchmark annotation scheme and are tracked separately.
- `SPATIOTEMPORALLY_RELATED` and `COMMUNICATION_SIMILAR` are context similarities, not linkage relevance labels.
- Unannotated pairs remain **UNJUDGED**, not negative examples.
- The fixed test split contains 750 complaints: **643** have positive annotations and are evaluated; **107** have no positive annotation and are excluded from query metrics but remain in the candidate pool.
- The frozen report defines the candidate pool as all other complaints in the corpus. Do not describe this as a split-isolated candidate-pool evaluation without additional protocol evidence.
- Precision@10 is `hits / 10` for every query. Unjudged retrieved items receive no relevance credit, making Precision@10 a conservative estimate under incomplete judgments.
- Recall@10 and MRR are judgment-relative metrics measured against known positive annotations, not every truly relevant candidate.
- Query bootstrap uses seed 42; campaign-cluster bootstrap uses seed 43; each uses 1,000 resamples. The frozen report has 168 groups: 125 campaign groups and 43 singleton query groups.
- Frozen clustering evaluation covers the 3,980 new complaints with cluster annotations. Geo DBSCAN uses a 50 km epsilon; ST-DBSCAN adds a seven-day absolute-elapsed-time window; `min_samples=3` counts the point itself. Cluster annotations supply the evaluation cohort and labels only, not clustering features.
- Predicted proximity clusters are **not** campaign or investigative relationship clusters.

## 5. Frozen baseline findings

The following are mean results from the frozen report. Confidence intervals and per-query outputs remain in `evaluation/EVALUATION_REPORT.md` and `evaluation/retrieval_metrics_by_query.csv`.

| Strategy | Precision@10 | Recall@10 | MRR |
|---|---:|---:|---:|
| Identifier-only | 0.1258 | 0.3162 | 0.4774 |
| Identifier → BM25 cascade | **0.1440** | **0.3591** | **0.5186** |
| Identifier → behaviour+communication cascade | 0.1383 | 0.3430 | 0.4839 |
| Multi-signal RRF | 0.1089 | 0.2511 | 0.3048 |

- The identifier→BM25 cascade has positive paired differences over identifier-only for Precision@10, Recall@10, and MRR; the reported 95% intervals exclude zero under both query-level and campaign-cluster bootstrap schemes.
- Behaviour+communication and RRF alternatives do not improve on the BM25 cascade in the frozen comparison. Some campaign-cluster intervals include zero; the report’s cautious interpretation must be retained.
- Frozen clustering results:

| Variant | Predicted clusters | Noise | Pairwise precision | Pairwise recall | Pairwise F1 |
|---|---:|---:|---:|---:|---:|
| Geo DBSCAN | 43 | 0 | 0.0790 | 1.0000 | 0.1465 |
| ST-DBSCAN | 71 | 2 | 0.0914 | 0.9955 | 0.1674 |

All findings are **on this synthetic benchmark and among the tested strategies**. They do not establish universal superiority, real-world investigative effectiveness, or operational validity. Annotation–feature alignment means the results partly measure recovery of deterministic annotation rules rather than independent discovery of unknown real-world relationships.

## 6. Exploratory Colab workbench boundary

The merged `colab/` workbench is exploratory and is not the evaluated baseline:

- Full-corpus retrieval is transductive and is not a benchmark evaluation. RRF and identifier-first are experimental alternatives, not a selected final numerical fusion strategy and not a claim of superiority over the frozen identifier→BM25 cascade.
- The workbench identifier policy uses raw values from all attacker fields, including IFSC and `other_attacker_identifiers`. It differs from the frozen pairwise derivation rules and is **not annotation-aligned**.
- TF-IDF is a lexical semantic proxy. Optional sentence embeddings are unvalidated here, and model/library versions must be recorded before reproducible use.
- Exploratory clustering operates on all eligible master complaints. Ground-truth cluster IDs are joined only in a separate evaluation-only step. Its outputs must not be conflated with the frozen 3,980-complaint evaluation cohort.
- Victim outputs are descriptive only and do not establish vulnerability. Network communities do not establish campaigns or offenders.

## 7. Claims permitted and prohibited

**Permitted, with context:**

- Exact frozen baseline results reported as synthetic-benchmark findings with their protocol and limitations.
- Descriptive synthetic-dataset distributions and missingness reports.
- Exploratory workbench outputs explicitly labelled as exploratory and unevaluated.

**Prohibited:**

- Real-world crime statistics or claims of real-world investigative effectiveness.
- Treating shared identifiers as proof of common offender identity.
- Treating geographical/temporal proximity or network communities as proof of a campaign or offender.
- Inferring demographic vulnerability, susceptibility, or population-level risk without denominators and supporting evidence.
- Treating unjudged pairs as confirmed negatives or using ground-truth fields as model features.
- Claiming that the exploratory RRF or identifier-first methods outperform the frozen cascade without evaluation under the same protocol.
- Presenting the Colab workbench as the frozen evaluated system or selecting a new final numerical fusion strategy.

## 8. Documentation reconciliation required before publication

The following source-document details must be reconciled in the paper or a later documentation version without altering the frozen artifacts:

- The master CSV contains **40 blank `crime_category` and `crime_subcategory` values** (20 original and 20 new rows). The dataset report displays 40 rows as `NON_CYBERCRIME`; the paper must state the actual storage convention and the non-cybercrime definition explicitly.
- `ncrb_crime_head` is blank in **230 rows total**: 55 original and 175 new rows. The dataset report mentions the 55 original rows, but the paper should report the total and subgroup counts.
- The frozen baseline clustering evaluation uses the 3,980-complaint annotation cohort, whereas the exploratory Colab clustering uses all eligible master complaints. These protocols must remain distinct in results and figures.

## 9. Reproducibility and change control

- Frozen baseline command from the repository root: `python3 evaluation/run_evaluation.py`. It writes evaluation outputs; use an isolated copy when preserving the committed outputs.
- Focused workbench tests: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s colab -p 'test_*.py' -v` (**20 tests passed** at the freeze).
- The complete exploratory notebook was executed successfully on all 5,000 V3 rows at commit `c04f999`; the frozen datasets and evaluation files were unchanged.
- No further algorithms or features are authorized by this freeze. Any future methodological, dataset, or implementation change requires a new version and review. Documentation corrections must preserve the frozen artifacts and their hashes.
