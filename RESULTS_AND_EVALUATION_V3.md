# LinkageX V3 — Results and Evaluation

**Scope:** manuscript-ready results for the frozen LinkageX V3 benchmark. The authoritative methodology, provenance, artifact hashes, and claim boundaries are in `V3_METHODOLOGY_FREEZE.md`; the complete frozen evaluation outputs remain in `evaluation/`.

**Interpretation:** every numerical result in this section is a result **on the synthetic LinkageX V3 benchmark**. Results are conditional on the documented annotations and evaluation protocol and do not establish real-world investigative effectiveness, universal superiority, or operational validity.

## 1. Evaluation design

### 1.1 Dataset and query selection

The frozen master contains 5,000 complaints × 69 columns; the pairwise ground truth contains 8,219 pairs × 21 columns. The fixed split contains 3,500 training, 750 validation, and 750 test complaints.

The test split contains 750 queries. Of these, **643 queries have at least one positive annotation and are evaluated**; **107 queries have no positive annotation and are excluded from query metrics**, while remaining in the candidate pool. Consequently, the results are conditional on queries known to have relevant candidates. They do not measure behaviour on complaints with no known links, and false-positive risk on unjudged pairs is unknown.

The frozen evaluation uses **all other complaints in the corpus as the candidate pool** (full-corpus retrieval). This protocol must not be described as a split-isolated candidate-pool evaluation without additional protocol evidence.

### 1.2 Relevance labels and metrics

- Retrieval relevance labels are exactly `RELATED_BY_DESIGN`, `IDENTIFIER_ASSOCIATED`, and `BEHAVIOURALLY_SIMILAR`.
- `NO_DIRECT_LINKAGE` and `NON_CYBERCRIME_HARD_NEGATIVE` are **designated non-relevant labels under the synthetic benchmark annotation scheme** and are tracked separately as false-positive risk.
- `SPATIOTEMPORALLY_RELATED` and `COMMUNICATION_SIMILAR` are context similarities, not linkage relevance labels, and are excluded from retrieval relevance.
- Unannotated pairs remain **UNJUDGED**, not negative examples.
- Precision@10 is `hits / 10` for every query, including queries for which a strategy returns fewer than 10 candidates. Unjudged retrieved items receive no relevance credit: they count in the denominator but not the numerator. Precision@10 is therefore a **conservative estimate under incomplete relevance judgments**, biased downward.
- Recall@10 and MRR are also judgment-relative: they are measured against known positive annotations, not every truly relevant candidate.
- Query bootstrap uses seed 42 with 1,000 resamples. Campaign-cluster bootstrap uses seed 43 with 1,000 resamples and 168 independent groups: 125 campaign groups and 43 singleton query groups. Queries without a campaign ID are resampled individually.

### 1.3 Strategies and feature boundary

The frozen baseline evaluates seven deterministic strategies:

| Strategy | Frozen implementation |
|---|---|
| `identifier` | Candidates sharing at least one attacker identifier value, ranked by shared-value count. |
| `bm25` | BM25 over `complaint_text`, with `k1=1.5` and `b=0.75`. |
| `behaviour` | Shared behavioural-tag count plus modus-operandi token Jaccard similarity. |
| `communication` | Candidates ranked by shared communication-channel count. |
| `cascade_identifier_bm25` | Identifier top-10 first, with remaining slots filled by BM25 order. |
| `cascade_identifier_behaviour_communication` | Identifier top-10 first, with remaining slots filled by behaviour score plus shared-channel count. |
| `multisignal_fusion_rrf` | Reciprocal rank fusion with fixed `k=60`, equally weighting identifier, BM25, behaviour, and communication rankings; no fitted weights. |

Retrieval and clustering features exclude ground-truth and annotation fields. The frozen executable audit checks the master and pairwise schemas, feature construction, and each strategy’s detected versus declared feature sources in both directions; its negative self-test also passes. This feature audit does not make the full-corpus candidate protocol split-isolated.

## 2. Retrieval results

### 2.1 Mean performance and query-bootstrap intervals

The following are means on the 643 evaluated test queries. Brackets are query-bootstrap 95% confidence intervals (1,000 resamples, seed 42). The final two columns report average designated non-relevant items and unjudged items retrieved per query.

| Strategy | Precision@10 [95% CI] | Recall@10 [95% CI] | MRR [95% CI] | Avg designated non-relevant items retrieved | Avg unjudged retrieved |
|---|---|---|---|---:|---:|
| `identifier` | 0.1258 [0.114, 0.1383] | 0.3162 [0.2868, 0.3445] | 0.4774 [0.4386, 0.5132] | 0.0 | 0.0 |
| `bm25` | 0.042 [0.0373, 0.0471] | 0.0995 [0.0872, 0.1126] | 0.1204 [0.1016, 0.1396] | 0.042 | 9.538 |
| `behaviour` | 0.047 [0.0372, 0.0571] | 0.1028 [0.0823, 0.1238] | 0.058 [0.0448, 0.0729] | 0.123 | 9.407 |
| `communication` | 0.01 [0.0061, 0.0143] | 0.0266 [0.0161, 0.0383] | 0.0145 [0.008, 0.0219] | 0.056 | 9.844 |
| `cascade_identifier_bm25` | **0.144 [0.1325, 0.1557]** | **0.3591 [0.331, 0.3863]** | **0.5186 [0.4812, 0.5531]** | 0.031 | 8.529 |
| `cascade_identifier_behaviour_communication` | 0.1383 [0.1255, 0.1521] | 0.343 [0.3116, 0.3711] | 0.4839 [0.4466, 0.5199] | 0.098 | 8.519 |
| `multisignal_fusion_rrf` | 0.1089 [0.0967, 0.1212] | 0.2511 [0.2244, 0.2777] | 0.3048 [0.2734, 0.3379] | 0.087 | 8.824 |

Per-query values, including unjudged retrieval counts, are preserved in `evaluation/retrieval_metrics_by_query.csv`.

### 2.2 Campaign-cluster bootstrap intervals

Campaign-cluster bootstrap resampling preserves the grouping of queries belonging to the same campaign. It uses **168 groups: 125 campaign groups and 43 singleton query groups**; queries without a campaign ID are treated as individual singleton groups. This provides a complementary uncertainty estimate under campaign dependence; it does not convert the synthetic results into real-world evidence.

| Strategy | Precision@10 cluster CI | Recall@10 cluster CI | MRR cluster CI |
|---|---|---|---|
| `identifier` | [0.1, 0.153] | [0.2629, 0.3707] | [0.4207, 0.5328] |
| `bm25` | [0.0347, 0.0495] | [0.083, 0.1166] | [0.0954, 0.1471] |
| `behaviour` | [0.0235, 0.0737] | [0.0558, 0.1557] | [0.0268, 0.0973] |
| `communication` | [0.0022, 0.0206] | [0.0067, 0.0549] | [0.0025, 0.0337] |
| `cascade_identifier_bm25` | [0.1191, 0.1693] | [0.3096, 0.4104] | [0.4682, 0.5683] |
| `cascade_identifier_behaviour_communication` | [0.1097, 0.1681] | [0.2865, 0.4017] | [0.4271, 0.5394] |
| `multisignal_fusion_rrf` | [0.0845, 0.1367] | [0.2004, 0.305] | [0.2489, 0.3651] |

### 2.3 Paired strategy differences

Differences are calculated as **A − B** using paired per-query bootstrap samples. An interval excluding zero indicates a statistically distinguishable difference **on this synthetic benchmark**, not general superiority.

| Comparison (A − B) | Metric | Mean delta [query-bootstrap 95% CI] | Cluster-bootstrap 95% CI |
|---|---|---|---|
| `cascade_identifier_bm25` − `identifier` | Precision@10 | 0.0182 [0.0151, 0.0216] | [0.0138, 0.0231] |
| `cascade_identifier_bm25` − `identifier` | Recall@10 | 0.0429 [0.0343, 0.0521] | [0.0328, 0.054] |
| `cascade_identifier_bm25` − `identifier` | MRR | 0.0411 [0.0316, 0.0512] | [0.0275, 0.0561] |
| `cascade_identifier_behaviour_communication` − `cascade_identifier_bm25` | Precision@10 | -0.0058 [-0.0106, -0.0003] | [-0.0148, 0.004] |
| `cascade_identifier_behaviour_communication` − `cascade_identifier_bm25` | Recall@10 | -0.0162 [-0.0282, -0.003] | [-0.0352, 0.0044] |
| `cascade_identifier_behaviour_communication` − `cascade_identifier_bm25` | MRR | -0.0346 [-0.0458, -0.0235] | [-0.0508, -0.0201] |
| `multisignal_fusion_rrf` − `cascade_identifier_bm25` | Precision@10 | -0.0351 [-0.0415, -0.0283] | [-0.0472, -0.0232] |
| `multisignal_fusion_rrf` − `cascade_identifier_bm25` | Recall@10 | -0.108 [-0.1279, -0.0883] | [-0.1382, -0.0821] |
| `multisignal_fusion_rrf` − `cascade_identifier_bm25` | MRR | -0.2138 [-0.2423, -0.1853] | [-0.2517, -0.1801] |

## 3. Spatiotemporal clustering results

Frozen clustering evaluation covers the **3,980 new complaints with cluster annotations**. Geo DBSCAN uses haversine distance with a 50 km epsilon. ST-DBSCAN additionally requires absolute elapsed time no greater than seven days (`total_seconds() <= 7*24*60*60`). Both use `min_samples=3` under standard DBSCAN semantics, counting the point itself toward its neighbourhood. Cluster annotations supply the evaluation cohort and labels only, not clustering features.

Evaluation is pairwise co-membership against the designed spatiotemporal annotations.

| Variant | Predicted clusters | Noise | Pairwise precision | Pairwise recall | Pairwise F1 |
|---|---:|---:|---:|---:|---:|
| Geo DBSCAN (50 km) | 43 | 0 | 0.079 | 1.0 | 0.1465 |
| ST-DBSCAN (50 km + 7 days) | 71 | 2 | 0.0914 | 0.9955 | 0.1674 |

Adding the seven-day temporal constraint produces a modest improvement in pairwise precision, from 0.0790 to 0.0914, while recall decreases slightly from 1.0000 to 0.9955. Both approaches exhibit substantial over-merging, indicating that geographical and temporal proximity alone are insufficient to reproduce the designed spatiotemporal groupings. Predicted proximity clusters are **not equivalent to campaign or investigative relationship clusters**.

## 4. Interpretation

- The **identifier→BM25 cascade** is the strongest strategy **among the tested strategies on this synthetic benchmark**. Relative to identifier-only, its mean improvements are +0.0182 Precision@10, +0.0429 Recall@10, and +0.0411 MRR; the reported 95% intervals exclude zero under both query-level and campaign-cluster bootstrap schemes.
- Adding behaviour and communication to the identifier→BM25 cascade does not improve the frozen comparison. Its query-level intervals are negative for all three metrics; its campaign-cluster Precision@10 and Recall@10 intervals include zero, while the MRR interval remains negative under both schemes.
- Multi-signal RRF underperforms the identifier→BM25 cascade on all three metrics under both bootstrap schemes.
- Communication-only retrieval is the weakest standalone signal in the frozen comparison.
- The large average number of unjudged items retrieved by BM25, behaviour, communication, and the cascades illustrates why fixed-denominator Precision@10 is conservative under incomplete judgments. Designated non-relevant retrieval is reported separately and must not be conflated with unjudged retrieval.

## 5. Limitations and appropriate claims

- The V3 data are synthetic, with deterministic annotations and donor-template reuse. V2 baseline provenance is undocumented. V3 has deterministic validation but **no human review or manual annotation yet**.
- The master fields `reported_digital_identifiers` and `psychological_manipulation_tactics` are empty; pairwise ground-truth relationship labels are populated through deterministic rules.
- Annotation–feature alignment is present: some labels are deterministic derivations from signals also used by retrieval strategies. Results therefore partly measure recovery of the synthetic annotation rules and are not independent evidence of discovering unknown real-world relationships.
- Query metrics are conditional on having positive annotations. Unjudged pairs are not confirmed negatives, and performance on complaints with no known links is not measured.
- The frozen candidate pool is full-corpus, not split-isolated. Campaign-cluster intervals complement but do not eliminate uncertainty from campaign dependence.
- Cluster ground truth covers new complaints only. The frozen baseline clustering cohort is the 3,980 new annotated complaints; the exploratory Colab clustering cohort is different and is not an evaluated result.
- The master CSV contains 40 blank `crime_category` and `crime_subcategory` values (20 original and 20 new rows). The dataset report displays these as `NON_CYBERCRIME`; the paper must state the actual storage convention and non-cybercrime definition explicitly.
- `ncrb_crime_head` is blank in 230 rows total: 55 original and 175 new rows. Missingness should be reported rather than interpreted as evidence of dissimilarity.
- Geographic coordinates are approximate city-level values, and language coverage is English and Hinglish only.

Accordingly, the manuscript may report the frozen numerical results **on this synthetic benchmark and among the tested strategies**. It must not report them as real-world crime statistics, proof of common offender identity, proof of campaign membership, demographic vulnerability, or operational investigative effectiveness.

## 6. Exploratory workbench exclusion

The merged `colab/` workbench is **exploratory and is not part of the evaluated results above**:

- Full-corpus retrieval is transductive and has no benchmark relevance evaluation. RRF and identifier-first are experimental alternatives, not a selected final numerical fusion strategy and not a claim of superiority over the frozen identifier→BM25 cascade.
- Its identifier policy differs from the frozen pairwise derivation rules and is not annotation-aligned.
- TF-IDF is a lexical semantic proxy; optional sentence embeddings are unvalidated and require model/library version documentation before reproducible use.
- Exploratory clustering operates on all eligible master complaints, with ground-truth cluster IDs joined only in a separate evaluation-only step. Its assignments must not be substituted for the frozen 3,980-complaint clustering results.
- Victim outputs are descriptive only and do not establish vulnerability. Network communities do not establish campaigns or offenders.

## 7. Reproducibility and validation

- Frozen baseline command: `python3 evaluation/run_evaluation.py`. It writes evaluation outputs; use an isolated copy when preserving committed outputs.
- Fixed inputs are the master, pairwise, split, and cluster CSVs. The baseline is standard-library Python and uses no fitted models or network access.
- Query bootstrap seed: 42. Campaign-cluster bootstrap seed: 43. Each uses 1,000 resamples.
- Frozen outputs: `evaluation/EVALUATION_REPORT.md`, `evaluation/retrieval_metrics_by_query.csv`, and `evaluation/clustering_assignments.csv`.
- Artifact hashes and the complete frozen scope are recorded in `V3_METHODOLOGY_FREEZE.md`.
- At the implementation freeze, the executable leakage audit and its negative self-test passed; 20 focused workbench tests passed; and the complete exploratory notebook executed on all 5,000 V3 rows. No CI checks were configured, so these were manual/local validations rather than CI results.

## 8. Manuscript claim checklist

Before publication, each result statement should be checked against this section and `V3_METHODOLOGY_FREEZE.md`:

- State the synthetic benchmark and the tested-strategy scope.
- Preserve the 643/107 query-evaluation distinction and the full-corpus candidate-pool caveat.
- Preserve the fixed Precision@10 denominator and incomplete-judgment interpretation.
- Distinguish designated non-relevant labels from unjudged pairs and context similarities.
- Do not convert exploratory workbench outputs into evaluated results.
- Do not claim real-world effectiveness, offender or campaign proof, demographic vulnerability, or a new final score-fusion strategy.
