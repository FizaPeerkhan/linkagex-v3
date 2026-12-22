# LinkageX V3 — Baseline Evaluation Report

## Protocol
- **Queries:** the 750 complaints in the `test` split; 643 have at least one positive pairwise annotation.
- **Relevant items:** partners labelled RELATED_BY_DESIGN, IDENTIFIER_ASSOCIATED or BEHAVIOURALLY_SIMILAR.
- **Confirmed non-relevant:** partners labelled NO_DIRECT_LINKAGE or NON_CYBERCRIME_HARD_NEGATIVE (tracked separately as false-positive risk).
- **Unjudged pairs are excluded** from metrics, not treated as negatives.
- **Candidate pool:** all other complaints in the corpus (full-corpus retrieval, per the V2 methodology).
- **No ground-truth column is used as a feature.** Campaign ids, attack_pattern_id, cluster ids and pairwise labels are used only for scoring.
- **No numerical weights or score fusion were chosen.** Each evidence dimension is evaluated separately, plus one deterministic cascade (identifier matches first, then BM25) as a strategy comparison.

## Retrieval baselines (test split)
| Strategy | Queries with relevance | Precision@10 | Recall@10 | MRR | Avg hits@10 | Avg confirmed-negative retrieved |
|---|---|---|---|---|---|---|
| identifier | 643 | 0.4774 | 0.3162 | 0.4774 | 1.258 | 0.0 |
| bm25 | 643 | 0.042 | 0.0995 | 0.1204 | 0.42 | 0.042 |
| behaviour | 643 | 0.047 | 0.1028 | 0.058 | 0.47 | 0.123 |
| cascade_identifier_then_bm25 | 643 | 0.144 | 0.3591 | 0.5186 | 1.44 | 0.031 |

Per-query metrics: `retrieval_metrics_by_query.csv`.

## Spatiotemporal clustering (3,980 new complaints with cluster ground truth)
DBSCAN with haversine distance; `geo` uses a 50 km epsilon, `st` additionally requires incidents within 7 days; min_samples = 3.
Evaluation is pairwise co-membership against true cluster membership (noise predictions count as non-members).

| Variant | Predicted clusters | Noise points | Pairwise precision | Pairwise recall | Pairwise F1 |
|---|---|---|---|---|---|
| geo_dbscan (50 km) | 43 | 0 | 0.079 | 1.0 | 0.1465 |
| st_dbscan (50 km + 7 days) | 67 | 0 | 0.0896 | 0.9959 | 0.1644 |

True clusters: 480. Assignments: `clustering_assignments.csv`.

## Notes and limitations
- These are **unsupervised baselines**, not tuned models; no weights were fitted.
- Retrieval relevance covers only the three linkage labels; SPATIOTEMPORALLY_RELATED and
  COMMUNICATION_SIMILAR pairs are context similarities, not linkage relevance, and were excluded.
- Cluster ground truth covers new complaints only; original 1,020 rows are outside this evaluation.
- Next step per the agreed methodology: compare alternative scoring strategies experimentally
  (e.g. identifier-first cascades vs learned fusion) once provenance is frozen.

## Key observations
- **Identifier overlap is by far the strongest standalone linkage signal** (Precision@10 0.48 vs ~0.04–0.05 for BM25 and behaviour alone), consistent with the identifiers-primary methodology stance. It also retrieved zero confirmed negatives.
- **BM25 and behaviour alone are weak** for linkage retrieval and behaviour retrieved confirmed negatives more often.
- **The identifier→BM25 cascade raises recall (0.36) and MRR (0.52)** but lowers precision versus identifier-only; alternative fusion strategies remain open for experimental comparison — no weights have been chosen.
- **Geography-only DBSCAN over-merges** (pairwise precision 0.08 at recall 1.0); adding a 7-day window barely helps (precision 0.09). Proximity alone does not recover the designed clusters — consistent with the dataset's deliberate mix of related and unrelated incidents in the same areas, and with the need for identifier/behaviour evidence in clustering.
