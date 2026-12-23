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
- **Unjudged pairs:** not treated as confirmed-negative annotations. For fixed-denominator
  Precision@10, **unjudged retrieved items receive no relevance credit** (they count in the
  denominator but not the numerator), so Precision@10 is a **conservative precision estimate
  under incomplete relevance judgments**, biased downward. The average number of unjudged items
  retrieved per query is reported per strategy below; confirmed-negative retrieval is reported
  separately.
- **Judgment-relative metrics:** Recall@10 and MRR are also measured against known positive
  annotations, not every truly relevant candidate. All three metrics are judgment-relative
  retrieval metrics, with Precision@10 specifically conservative under incomplete judgments.
- **Candidate pool:** all other complaints in the corpus (full-corpus retrieval; always > 10 candidates).
- **Precision@10 definition:** hits divided by **10 for every query**, even when a strategy returns
  fewer than 10 candidates (short identifier lists are therefore penalised, not normalised away).
- **No ground-truth leakage (audited):** retrieval features come only from complaint text,
  behavioural tags, modus operandi, communication channels and attacker-associated identifier
  fields. Clustering features are constructed by `build_clustering_points` from
  `incident_latitude`, `incident_longitude` and `incident_start_timestamp`; the cluster annotation
  file selects the evaluation cohort and supplies evaluation labels only. Ground-truth and
  annotation fields are **excluded from retrieval and clustering features**; they are used for
  relevance evaluation, clustering evaluation, and campaign-grouped uncertainty estimation. The
  executable audit checks the complete master and pairwise schema policies (including all 21
  pairwise columns), retrieval and clustering feature construction, actual feature-function usage,
  and each strategy's detected versus declared feature sources in both directions. The
  **negative self-test runs the complete audit** against an unclassified master column, an
  annotation access in retrieval or clustering feature construction, an undeclared source
  injected into the identifier strategy call graph, a declared-but-unused strategy source, and
  invalid pairwise schemas:
  **PASS**.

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

## 3. Results (test split; mean with query-bootstrap 95% CI, 1,000 resamples, seed 42)
| Strategy | Precision@10 [95% CI] | Recall@10 [95% CI] | MRR [95% CI] | Avg confirmed-neg retrieved | Avg unjudged retrieved |
|---|---|---|---|---|---|
| identifier | 0.1258 [0.114, 0.1383] | 0.3162 [0.2868, 0.3445] | 0.4774 [0.4386, 0.5132] | 0.0 | 0.0 |
| bm25 | 0.042 [0.0373, 0.0471] | 0.0995 [0.0872, 0.1126] | 0.1204 [0.1016, 0.1396] | 0.042 | 9.538 |
| behaviour | 0.047 [0.0372, 0.0571] | 0.1028 [0.0823, 0.1238] | 0.058 [0.0448, 0.0729] | 0.123 | 9.407 |
| communication | 0.01 [0.0061, 0.0143] | 0.0266 [0.0161, 0.0383] | 0.0145 [0.008, 0.0219] | 0.056 | 9.844 |
| cascade_identifier_bm25 | 0.144 [0.1325, 0.1557] | 0.3591 [0.331, 0.3863] | 0.5186 [0.4812, 0.5531] | 0.031 | 8.529 |
| cascade_identifier_behaviour_communication | 0.1383 [0.1255, 0.1521] | 0.343 [0.3116, 0.3711] | 0.4839 [0.4466, 0.5199] | 0.098 | 8.519 |
| multisignal_fusion_rrf | 0.1089 [0.0967, 0.1212] | 0.2511 [0.2244, 0.2777] | 0.3048 [0.2734, 0.3379] | 0.087 | 8.824 |

### Campaign-cluster bootstrap 95% CIs (all queries of a campaign resampled together)
Bootstrap groups: **168 independent groups — 125 actual campaign
groups and 43 singleton query groups** (queries without
`ground_truth_campaign_id` are resampled individually).
| Strategy | Precision@10 cluster CI | Recall@10 cluster CI | MRR cluster CI |
|---|---|---|---|
| identifier | [0.1, 0.153] | [0.2629, 0.3707] | [0.4207, 0.5328] |
| bm25 | [0.0347, 0.0495] | [0.083, 0.1166] | [0.0954, 0.1471] |
| behaviour | [0.0235, 0.0737] | [0.0558, 0.1557] | [0.0268, 0.0973] |
| communication | [0.0022, 0.0206] | [0.0067, 0.0549] | [0.0025, 0.0337] |
| cascade_identifier_bm25 | [0.1191, 0.1693] | [0.3096, 0.4104] | [0.4682, 0.5683] |
| cascade_identifier_behaviour_communication | [0.1097, 0.1681] | [0.2865, 0.4017] | [0.4271, 0.5394] |
| multisignal_fusion_rrf | [0.0845, 0.1367] | [0.2004, 0.305] | [0.2489, 0.3651] |

Per-query metrics: `retrieval_metrics_by_query.csv` (includes per-query unjudged retrieval counts).

## 3b. Paired bootstrap differences (per-query)
Paired per-query differences between strategies, bootstrapped over queries; a CI excluding 0
indicates a statistically distinguishable difference **on this benchmark**.
| Comparison (A - B) | Metric | Mean delta [query-bootstrap 95% CI] | Cluster-bootstrap 95% CI |
|---|---|---|---|
| cascade_identifier_bm25 - identifier | precision@10 | 0.0182 [0.0151, 0.0216] | [0.0138, 0.0231] |
| cascade_identifier_bm25 - identifier | recall@10 | 0.0429 [0.0343, 0.0521] | [0.0328, 0.054] |
| cascade_identifier_bm25 - identifier | mrr | 0.0411 [0.0316, 0.0512] | [0.0275, 0.0561] |
| cascade_identifier_behaviour_communication - cascade_identifier_bm25 | precision@10 | -0.0058 [-0.0106, -0.0003] | [-0.0148, 0.004] |
| cascade_identifier_behaviour_communication - cascade_identifier_bm25 | recall@10 | -0.0162 [-0.0282, -0.003] | [-0.0352, 0.0044] |
| cascade_identifier_behaviour_communication - cascade_identifier_bm25 | mrr | -0.0346 [-0.0458, -0.0235] | [-0.0508, -0.0201] |
| multisignal_fusion_rrf - cascade_identifier_bm25 | precision@10 | -0.0351 [-0.0415, -0.0283] | [-0.0472, -0.0232] |
| multisignal_fusion_rrf - cascade_identifier_bm25 | recall@10 | -0.108 [-0.1279, -0.0883] | [-0.1382, -0.0821] |
| multisignal_fusion_rrf - cascade_identifier_bm25 | mrr | -0.2138 [-0.2423, -0.1853] | [-0.2517, -0.1801] |

## 4. Spatiotemporal clustering
DBSCAN with haversine distance on the 3980 new complaints with cluster ground truth;
`geo` uses a 50 km epsilon, `st` additionally requires incidents within 7 days (absolute elapsed
seconds <= 7*86400); min_samples = 3 under **standard DBSCAN semantics, where the point itself
counts toward its own neighbourhood**. `build_clustering_points` reads only the permitted
coordinate and timestamp fields; `spatiotemporal_cluster_id` is used after clustering for
evaluation, not as a clustering feature.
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
- Determinism: no fitted randomness; query-level bootstrap uses seed 42 and campaign-cluster
  bootstrap uses seed 43 (1,000 resamples each).
- Saved outputs: `EVALUATION_REPORT.md`, `retrieval_metrics_by_query.csv`,
  `clustering_assignments.csv` (committed alongside this script).

## 6. Limitations
- Results are on a **synthetic benchmark with deterministic annotations**; they do not establish
  real-world investigative effectiveness. The identifier→BM25 cascade is the strongest strategy
  **among the tested strategies on this synthetic benchmark** — not universally superior and not
  validated for operational cybercrime investigations.
- Query metrics are **conditional on having positive annotations** (643 of
  750 test complaints); behaviour on complaints with no known links is not measured.
- **Annotation–feature alignment:** some benchmark labels are constructed using signals that the
  retrieval strategies also examine (for example, behavioural similarity annotations use
  behavioural tags, which the behaviour strategy also uses). Results therefore partly measure how
  well strategies recover relationships encoded by the synthetic annotation rules; they are useful
  for comparing approaches within this benchmark but are **not independent evidence** that
  strategies can discover previously unknown investigative relationships in real complaints.
- Query-level bootstrap may underestimate uncertainty from campaign dependence; campaign-cluster
  bootstrap CIs are reported alongside for comparison. Differences are described as statistically
  distinguishable **on this benchmark**, not as general superiority.
- New complaint narratives reuse donor templates; identifier values are synthetic.
- Cluster ground truth covers new complaints only.

## 7. Key observations
- With the standard Precision@10 denominator (hits/10), identifier-only retrieval scores
  **Precision@10 0.126**; the identifier→BM25 cascade scores higher on **precision (0.144),
  recall (0.359) and MRR (0.519)**.
- Paired differences (cascade − identifier) are positive on all three metrics and their 95% CIs
  exclude 0 under **both** the query-level and the campaign-cluster bootstrap: on this synthetic
  benchmark the cascade is statistically distinguishable as better than identifier-only.
- Adding behaviour/communication signals to the cascade underperforms the BM25 cascade on
  query-level intervals, but the campaign-cluster intervals for **precision and recall include 0**;
  only the MRR difference remains distinguishable under both schemes. RRF multi-signal fusion
  underperforms the BM25 cascade on all metrics under **both** bootstrap schemes.
- Precision@10 is a **conservative estimate under incomplete judgments**: BM25/behaviour/
  communication retrieve ~9.5–9.8 unjudged items per top-10 on average and the cascades ~8.5,
  while identifier-only retrieves only annotated positives. Confirmed-negative retrieval is
  reported separately.
- Communication-only retrieval is the weakest standalone signal.
- Geo-only DBSCAN over-merges (pairwise precision 0.08 at recall 1.0); adding a 7-day window with
  standard min_samples semantics barely helps (precision 0.09). Proximity alone is insufficient
  to recover the designed clusters.
- All findings are strongest **among the tested strategies on this synthetic benchmark**; they do
  not establish universal superiority or real-world investigative effectiveness.
