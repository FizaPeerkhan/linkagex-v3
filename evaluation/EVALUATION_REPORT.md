# LinkageX V3 — Baseline Evaluation and Scoring-Strategy Comparison

## 1. Evaluation protocol (verified)
- **Positive-label definition (relevant for retrieval):** exactly `RELATED_BY_DESIGN`,
  `IDENTIFIER_ASSOCIATED`, `BEHAVIOURALLY_SIMILAR`. `SPATIOTEMPORALLY_RELATED` and
  `COMMUNICATION_SIMILAR` are context similarities, **not** linkage relevance, and are excluded.
- **Confirmed non-relevant:** `NO_DIRECT_LINKAGE`, `NON_CYBERCRIME_HARD_NEGATIVE`
  (tracked separately as false-positive risk, never mixed into relevance).
- **Query selection:** 750 complaints in the fixed `test` split;
  **643 have at least one positive annotation and are evaluated**;
  **107 have no positive annotation and are excluded from query metrics**.
  They remain in the candidate pool.
- **Conditional evaluation caveat:** results are conditional on queries **known to have
  relevant candidates**. They do not measure behaviour on complaints with no known links;
  false-positive risk on unjudged pairs is unknown.
- **Unjudged pairs:** excluded from relevance calculations and **never silently treated as
  irrelevant**. Only the confirmed-negative labels above are treated as non-relevant.
- **Candidate pool:** all other complaints in the corpus (full-corpus retrieval; always > 10 candidates).
- **Precision@10 definition:** hits divided by **10 for every query**, even when a strategy returns
  fewer than 10 candidates (short identifier lists are therefore penalised, not normalised away).
- **No ground-truth leakage (audited):** retrieval/clustering features come only from
  complaint text, behavioural tags, modus operandi, communication channels and
  attacker-associated identifier fields. `ground_truth_campaign_id`, `synthetic_scenario_id`,
  `attack_pattern_id`, `spatiotemporal_cluster_id` and all pairwise labels are used **only
  for scoring**. Automated audit: **PASS**.

## 2. Strategy implementations (deterministic, no fitted weights)
- **identifier:** candidates sharing >=1 attacker identifier value; ranked by number of shared
  values (desc), ties by complaint_id; top-10.
- **bm25:** BM25 (k1=1.5, b=0.75) over `complaint_text`; documents sharing >=1 query token are
  scored; ranked by score (desc), ties by complaint_id; top-10.
- **behaviour:** score = |shared behavioural_tags| + Jaccard(modus operandi tokens); top-10.
- **communication:** ranked by number of shared communication channels; top-10.
- **cascade_identifier_bm25:** identifier top-10 first; remaining slots filled by BM25 over
  candidates not already selected, preserving BM25 order.
- **cascade_identifier_behaviour_communication:** identifier top-10 first; remaining slots filled
  by score = behaviour score + number of shared channels (desc), ties by complaint_id.
- **multisignal_fusion_rrf:** reciprocal rank fusion (k=60, fixed a priori) over the identifier,
  BM25, behaviour and communication full rankings; equal weight per signal, no fitted weights.

## 3. Results (test split; mean with bootstrap 95% CI, 1,000 resamples, seed 42)
| Strategy | Precision@10 [95% CI] | Recall@10 [95% CI] | MRR [95% CI] | Avg confirmed-neg retrieved |
|---|---|---|---|---|
| identifier | 0.1258 [0.114, 0.1383] | 0.3162 [0.2868, 0.3445] | 0.4774 [0.4386, 0.5132] | 0.0 |
| bm25 | 0.042 [0.0373, 0.0471] | 0.0995 [0.0872, 0.1126] | 0.1204 [0.1016, 0.1396] | 0.042 |
| behaviour | 0.047 [0.0372, 0.0571] | 0.1028 [0.0823, 0.1238] | 0.058 [0.0448, 0.0729] | 0.123 |
| communication | 0.01 [0.0061, 0.0143] | 0.0266 [0.0161, 0.0383] | 0.0145 [0.008, 0.0219] | 0.056 |
| cascade_identifier_bm25 | 0.144 [0.1325, 0.1557] | 0.3591 [0.331, 0.3863] | 0.5186 [0.4812, 0.5531] | 0.031 |
| cascade_identifier_behaviour_communication | 0.1383 [0.1255, 0.1521] | 0.343 [0.3116, 0.3711] | 0.4839 [0.4466, 0.5199] | 0.098 |
| multisignal_fusion_rrf | 0.1089 [0.0967, 0.1212] | 0.2511 [0.2244, 0.2777] | 0.3048 [0.2734, 0.3379] | 0.087 |

Per-query metrics: `retrieval_metrics_by_query.csv`.

## 3b. Paired bootstrap differences (per-query, seed 42)
Paired per-query differences between strategies, bootstrapped over queries; a CI excluding 0
indicates a statistically distinguishable difference on this benchmark.
| Comparison (A - B) | Metric | Mean delta [95% CI] |
|---|---|---|
| cascade_identifier_bm25 - identifier | precision@10 | 0.0182 [0.0151, 0.0216] |
| cascade_identifier_bm25 - identifier | recall@10 | 0.0429 [0.0343, 0.0521] |
| cascade_identifier_bm25 - identifier | mrr | 0.0411 [0.0316, 0.0512] |
| cascade_identifier_behaviour_communication - cascade_identifier_bm25 | precision@10 | -0.0058 [-0.0106, -0.0003] |
| cascade_identifier_behaviour_communication - cascade_identifier_bm25 | recall@10 | -0.0162 [-0.0282, -0.003] |
| cascade_identifier_behaviour_communication - cascade_identifier_bm25 | mrr | -0.0346 [-0.0458, -0.0235] |
| multisignal_fusion_rrf - cascade_identifier_bm25 | precision@10 | -0.0351 [-0.0415, -0.0283] |
| multisignal_fusion_rrf - cascade_identifier_bm25 | recall@10 | -0.108 [-0.1279, -0.0883] |
| multisignal_fusion_rrf - cascade_identifier_bm25 | mrr | -0.2138 [-0.2423, -0.1853] |

## 4. Spatiotemporal clustering
DBSCAN with haversine distance on the 3980 new complaints with cluster ground truth;
`geo` uses a 50 km epsilon, `st` additionally requires incidents within 7 days (absolute elapsed
seconds <= 7*86400); min_samples = 3 under **standard DBSCAN semantics, where the point itself
counts toward its own neighbourhood**.
Evaluation is pairwise co-membership against true cluster membership.

| Variant | Predicted clusters | Noise | Pairwise precision | Pairwise recall | Pairwise F1 |
|---|---|---|---|---|---|
| geo_dbscan (50 km) | 43 | 0 | 0.079 | 1.0 | 0.1465 |
| st_dbscan (50 km + 7 days) | 71 | 2 | 0.0914 | 0.9955 | 0.1674 |

**Interpretation caveat:** DBSCAN proximity clusters are **not equivalent** to campaign or
investigative relationship clusters. This evaluation measures recovery of the *designed
spatiotemporal annotations* only. Geo-only clustering over-merges (precision
0.079 at recall 1.0); adding a time window barely
helps, so geographical/temporal proximity alone is insufficient to recover investigative groupings.
Assignments: `clustering_assignments.csv`.

## 5. Reproducibility
- Run from the repository root: `python3 evaluation/run_evaluation.py`.
- Requirements: Python 3.10+, standard library only; no network or fitted models.
- Fixed inputs: `LINKAGEX_SPLITS_V3.csv` (test split), master, pairwise and cluster CSVs.
- Determinism: no fitted randomness; bootstrap uses seed 42 (1,000 resamples).
- Saved outputs: `EVALUATION_REPORT.md`, `retrieval_metrics_by_query.csv`,
  `clustering_assignments.csv` (committed alongside this script).

## 6. Limitations
- Results are on a **synthetic benchmark with deterministic annotations**; they do not establish
  real-world investigative effectiveness.
- Query metrics are **conditional on having positive annotations** (643 of
  750 test complaints); behaviour on complaints with no known links is not measured.
- New complaint narratives reuse donor templates; identifier values are synthetic.
- Cluster ground truth covers new complaints only.

## 7. Key observations
- With the standard Precision@10 denominator (hits/10 for every query), identifier-only retrieval
  returns short candidate lists and scores **Precision@10 0.126**; the identifier→BM25 cascade
  scores higher on **precision (0.144), recall (0.359) and MRR (0.519)**.
- Paired bootstrap differences (cascade − identifier) are positive on all three metrics and their
  95% CIs exclude 0: on this synthetic benchmark the cascade is statistically distinguishable as
  better than identifier-only on precision, recall and MRR.
- Adding behaviour/communication signals to the cascade, and RRF multi-signal fusion, both
  **significantly underperform** the BM25 cascade (paired CIs exclude 0, negative direction).
- Communication-only retrieval is the weakest standalone signal.
- Geo-only DBSCAN over-merges (pairwise precision 0.08 at recall 1.0); adding a 7-day window with
  standard min_samples semantics barely helps (precision 0.09). Proximity alone is insufficient
  to recover the designed clusters.
- All findings remain conditional on the synthetic benchmark and on queries with positive
  annotations; they do not establish real-world investigative effectiveness.
