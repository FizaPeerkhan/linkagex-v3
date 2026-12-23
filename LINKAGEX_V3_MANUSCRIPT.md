# LinkageX V3: A Synthetic Benchmark for Complaint Linkage, Retrieval, and Spatiotemporal Analysis

**Draft status:** Complete documentation draft for methodological review. Author metadata and venue-specific formatting remain for the manuscript owner to complete.

## Abstract

LinkageX V3 is a synthetic benchmark for examining potentially related cybercrime complaints, retrieval strategies, and spatiotemporal clustering. The frozen dataset contains 5,000 complaints and 8,219 pairwise ground-truth annotations. This manuscript evaluates seven deterministic retrieval strategies and two DBSCAN variants under a fixed query split and explicitly documented relevance rules.

On the 643 test queries with annotations designated positive under the benchmark’s relevance policy, the identifier→BM25 cascade achieved Precision@10 0.144, Recall@10 0.3591, and MRR 0.5186, compared with 0.1258, 0.3162, and 0.4774 for identifier-only retrieval. Its paired improvements over identifier-only retrieval had 95% intervals excluding zero under both query-level and campaign-cluster bootstrap schemes. Adding behaviour and communication did not improve the frozen comparison, and multi-signal RRF underperformed the identifier→BM25 cascade. Geo DBSCAN over-merged incidents, while adding a seven-day temporal constraint produced only a modest precision improvement and a slight recall decrease. These findings are specific to the synthetic benchmark and its deterministic annotations. The benchmark evaluates identifier associations and designed relationships, not independent investigative conclusions. They do not establish real-world investigative effectiveness, offender identity, campaign membership, or demographic vulnerability.

**Keywords:** cybercrime complaints; record linkage; information retrieval; BM25; DBSCAN; spatiotemporal clustering; synthetic benchmark; evaluation

## 1. Introduction

Cybercrime complaint datasets often contain information distributed across narratives, attacker-associated identifiers, communication channels, behavioural descriptions, and incident locations. A central research problem is to identify potentially related complaints without treating every shared signal as proof of a common offender or campaign. This requires separate evaluation of retrieval, clustering, and interpretive claims.

LinkageX V3 extends a preserved 1,020-complaint baseline to a synthetic corpus of 5,000 complaints. The V3 master contains 69 columns, and the pairwise ground truth contains 8,219 annotated pairs. The dataset provides inputs for four related but distinct analytical applications: potentially related complaint retrieval, spatiotemporal incident clustering, victim-profile analysis, and explainable investigative support. Retrieval and clustering are independently evaluated in the frozen benchmark; victim-profile analysis and explainable investigative support are application contexts, not independently evaluated outcomes.

This manuscript addresses four questions:

1. Which frozen retrieval strategies recover the designed relationships in the synthetic benchmark?
2. How do query-level and campaign-cluster uncertainty estimates affect interpretation?
3. Can geographical and temporal proximity alone recover the designed spatiotemporal groupings?
4. Which claims are supportable given synthetic provenance, incomplete judgments, and annotation–feature alignment?

The contributions are a frozen synthetic dataset and provenance record, a deterministic evaluation protocol, a comparison of seven retrieval strategies, an evaluation of two spatiotemporal clustering variants, and explicit boundaries between evaluated results and exploratory analysis.

## 2. Literature Review and Methodological Background

This is a targeted methodological review, not a systematic or exhaustive literature review. It covers the foundational methods used by the frozen benchmark.

### 2.1 Record linkage

Fellegi and Sunter developed a probabilistic framework for deciding whether records represent the same entity, including rules for accepting, rejecting, or withholding a linkage decision [1]. LinkageX V3 does not implement probabilistic record linkage. It uses deterministic synthetic relationship annotations and feature-based retrieval strategies rather than claiming to implement a complete Fellegi–Sunter probabilistic model. Its evaluation therefore concerns recovery of designed relationships under a specified annotation scheme, not independent validation of real-world identity resolution.

### 2.2 Information retrieval and BM25

Probabilistic information retrieval and BM25 provide a standard lexical ranking method for document collections [2]. The frozen benchmark includes BM25 over complaint narratives with `k1=1.5` and `b=0.75`, both as a standalone strategy and as the fill signal in the identifier→BM25 cascade. TF-IDF and optional sentence embeddings in the exploratory Colab workbench are separate, unevaluated alternatives and are not treated as frozen benchmark methods.

### 2.3 Density-based spatiotemporal clustering

DBSCAN discovers density-based clusters and labels points as noise without requiring a predetermined cluster count [3]. LinkageX V3 applies DBSCAN to haversine distances between approximate incident coordinates. ST-DBSCAN adds an absolute seven-day temporal constraint. These proximity clusters are analytical groupings, not campaign or investigative relationship labels.

### 2.4 Reciprocal rank fusion

Reciprocal rank fusion combines rankings from multiple information-retrieval systems [4]. The frozen benchmark evaluates RRF as one of seven strategies, with fixed `k=60` and equal weight per signal. Its performance must be interpreted empirically: in this benchmark, RRF underperformed the identifier→BM25 cascade. The exploratory workbench’s RRF and identifier-first alternatives are not a selected final fusion strategy and have not been evaluated under the frozen protocol.

## 3. Data and Provenance

The frozen master contains 5,000 synthetic complaints × 69 columns. The original 1,020 V2 rows are preserved, and the 3,980 new complaints are `LXM-1021`–`LXM-5000`. The pairwise ground truth contains 8,219 pairs × 21 columns. The fixed split contains 3,500 training, 750 validation, and 750 test complaints.

All V3 records are synthetic. For the new complaints, AI-assisted design produced the generation and labelling rules; deterministic code generated the records and assigned the labels. V2 baseline provenance is undocumented. V3 has deterministic validation but no human review or manual annotation yet. The master fields `reported_digital_identifiers` and `psychological_manipulation_tactics` are empty; pairwise ground-truth relationship labels are populated through deterministic rules.

Important limitations include donor-template reuse, synthetic identifier values, approximate city-level coordinates, and English/Hinglish language coverage. The master CSV contains 40 blank `crime_category` and `crime_subcategory` values (20 original and 20 new rows); the dataset report displays these as `NON_CYBERCRIME`, so the storage convention must be stated explicitly. `ncrb_crime_head` is blank in 230 rows total: 55 original and 175 new rows. `reported_vulnerability_factors` is `NOT_REPORTED` for all rows, and no demographic vulnerability labels were generated.

Ground-truth campaign IDs, attack-pattern IDs, cluster IDs, pairwise labels, and splits are evaluation resources, never model features. Unannotated pairs remain UNJUDGED rather than negative examples.

### 3.1 Identifier association, designed relationship, and investigative conclusion

The benchmark distinguishes three concepts:

1. **Identifier association:** complaints share a recorded digital identifier.
2. **Designed relationship:** complaints share a relationship assigned by the synthetic benchmark's construction and annotation rules.
3. **Investigative conclusion:** a real investigator establishes a relationship using independently assessed evidence.

The frozen benchmark evaluates the first two concepts only. It does not establish the third. In particular, not every `RELATED_BY_DESIGN` pair shares a digital identifier.

## 4. Methodology

### 4.1 Analytical separation

LinkageX V3 defines four analytical application contexts: potentially related complaint retrieval, spatiotemporal incident clustering, victim-profile analysis, and explainable investigative support. Retrieval and clustering are evaluated separately; victim-profile analysis and explainable investigative support are not independently evaluated outcomes. These contexts do not share one undifferentiated similarity score. As a methodological design principle, digital identifiers are the primary evidence dimension for complaint linkage; this does not imply that identifiers establish offender identity. Behavioural, communication, crime-category, and spatiotemporal signals are supporting dimensions. No new final numerical score-fusion strategy is selected by this manuscript.

The frozen retrieval comparison contains seven deterministic strategies: identifier-only, BM25, behaviour, communication, identifier→BM25 cascade, identifier→behaviour+communication cascade, and multi-signal RRF. The frozen clustering comparison contains geo DBSCAN and ST-DBSCAN.

### 4.2 Relevance labels and evaluation metrics

Retrieval relevance labels are exactly `RELATED_BY_DESIGN`, `IDENTIFIER_ASSOCIATED`, and `BEHAVIOURALLY_SIMILAR`. `NO_DIRECT_LINKAGE` and `NON_CYBERCRIME_HARD_NEGATIVE` are designated non-relevant labels under the synthetic benchmark annotation scheme and are tracked separately. `SPATIOTEMPORALLY_RELATED` and `COMMUNICATION_SIMILAR` are context similarities, not linkage relevance labels.

The fixed test split contains 750 queries. Of these, 643 have annotations designated positive under the benchmark’s relevance policy and are evaluated; 107 have no such designated positive annotation and are excluded from query metrics but remain in the candidate pool. These designations are synthetic benchmark labels, not independently human-confirmed relationships. The frozen candidate pool is all other complaints in the corpus, so the protocol is full-corpus retrieval rather than a split-isolated candidate-pool evaluation.

Precision@10 is `hits / 10` for every query. Unjudged retrieved items receive no relevance credit, making Precision@10 a conservative estimate under incomplete judgments. Recall@10 and MRR are judgment-relative metrics measured against annotations designated positive under the benchmark’s relevance policy. Query bootstrap uses seed 42 with 1,000 resamples; campaign-cluster bootstrap uses seed 43 with 1,000 resamples over 168 groups: 125 campaign groups and 43 singleton query groups.

### 4.3 Clustering evaluation

Frozen clustering evaluation covers the 3,980 new complaints with cluster annotations. Geo DBSCAN uses haversine distance with a 50 km epsilon. ST-DBSCAN adds an absolute seven-day window (`total_seconds() <= 7*24*60*60`). Both use `min_samples=3`, counting the point itself toward its neighbourhood. Cluster annotations supply the evaluation cohort and labels only, not clustering features. Evaluation uses pairwise co-membership against the designed spatiotemporal annotations.

## 5. Results and Evaluation

### 5.1 Retrieval performance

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

Incomplete pairwise annotation limits interpretation of these strategies. BM25, behaviour, communication, and RRF retrieve many unjudged items on average. Under the fixed Precision@10 denominator, those items receive no relevance credit; they are not confirmed false positives. Precision@10 is therefore conservative, while Recall@10 and MRR remain judgment-relative.

### 5.2 Campaign-cluster uncertainty

Campaign-cluster bootstrap resampling preserves the grouping of queries belonging to the same campaign. It uses 168 groups: 125 campaign groups and 43 singleton query groups; queries without a campaign ID are treated as individual singleton groups. These intervals provide a complementary uncertainty estimate under campaign dependence and do not convert the synthetic results into real-world evidence.

| Strategy | Precision@10 cluster CI | Recall@10 cluster CI | MRR cluster CI |
|---|---|---|---|
| `identifier` | [0.1, 0.153] | [0.2629, 0.3707] | [0.4207, 0.5328] |
| `bm25` | [0.0347, 0.0495] | [0.083, 0.1166] | [0.0954, 0.1471] |
| `behaviour` | [0.0235, 0.0737] | [0.0558, 0.1557] | [0.0268, 0.0973] |
| `communication` | [0.0022, 0.0206] | [0.0067, 0.0549] | [0.0025, 0.0337] |
| `cascade_identifier_bm25` | [0.1191, 0.1693] | [0.3096, 0.4104] | [0.4682, 0.5683] |
| `cascade_identifier_behaviour_communication` | [0.1097, 0.1681] | [0.2865, 0.4017] | [0.4271, 0.5394] |
| `multisignal_fusion_rrf` | [0.0845, 0.1367] | [0.2004, 0.305] | [0.2489, 0.3651] |

### 5.3 Paired strategy differences

Differences are calculated as A − B using paired per-query bootstrap samples. An interval excluding zero indicates a statistically distinguishable difference on this synthetic benchmark, not general superiority.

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

### 5.4 Spatiotemporal clustering

| Variant | Predicted clusters | Noise | Pairwise precision | Pairwise recall | Pairwise F1 |
|---|---:|---:|---:|---:|---:|
| Geo DBSCAN (50 km) | 43 | 0 | 0.079 | 1.0 | 0.1465 |
| ST-DBSCAN (50 km + 7 days) | 71 | 2 | 0.0914 | 0.9955 | 0.1674 |

Adding the seven-day temporal constraint produces a modest improvement in pairwise precision, from 0.0790 to 0.0914, while recall decreases slightly from 1.0000 to 0.9955. Both approaches exhibit substantial over-merging, indicating that geographical and temporal proximity alone are insufficient to reproduce the designed spatiotemporal groupings. Predicted proximity clusters are not equivalent to campaign or investigative relationship clusters.

## 6. Discussion

The identifier→BM25 cascade was the strongest strategy among the tested strategies on this synthetic benchmark. Its mean improvements over identifier-only were +0.0182 Precision@10, +0.0429 Recall@10, and +0.0411 MRR, with reported 95% intervals excluding zero under both query-level and campaign-cluster bootstrap schemes. This supports a benchmark-specific conclusion about the cascade, not universal superiority or operational effectiveness.

Adding behaviour and communication to the identifier→BM25 cascade did not improve the frozen comparison. Its query-level intervals were negative for all three metrics; its campaign-cluster Precision@10 and Recall@10 intervals included zero, while the MRR interval remained negative under both schemes. Multi-signal RRF underperformed the identifier→BM25 cascade on all three metrics under both bootstrap schemes. Communication-only retrieval was the weakest standalone signal.

The clustering results show substantial over-merging. Adding the seven-day constraint improved pairwise precision only modestly, from 0.0790 to 0.0914, while recall decreased slightly from 1.0000 to 0.9955. Geographical and temporal proximity alone are therefore insufficient to reproduce the designed spatiotemporal groupings, and proximity clusters must not be interpreted as campaigns or offender groups.

The evaluation also has important inferential boundaries. Results are conditional on queries with annotations designated positive under the benchmark’s relevance policy; unjudged pairs are not confirmed negatives; Precision@10 is conservative under incomplete judgments; and the candidate pool is full-corpus rather than split-isolated. Annotation–feature alignment means that some results partly measure recovery of deterministic annotation rules rather than independent discovery of unknown relationships. Query-level bootstrap may underestimate campaign dependence, which is why campaign-cluster intervals are reported alongside it.

The exploratory Colab workbench is not part of these evaluated findings. Its full-corpus retrieval, RRF and identifier-first alternatives, semantic backends, all-master clustering, victim-profile tables, and identifier-network communities are exploratory outputs. They must not be used to claim benchmark superiority, real-world effectiveness, vulnerability, campaign membership, or offender identity.

## 7. Limitations and Claim Boundaries

The manuscript’s claims are limited by synthetic data, deterministic annotations, donor-template reuse, undocumented V2 provenance, absence of human review, incomplete pairwise judgments, full-corpus candidate retrieval, and annotation–feature alignment. Because annotations are deterministic, some evaluation results measure recovery of designed annotation rules rather than independent discovery of previously unknown investigative relationships. Cluster ground truth covers new complaints only. Missing crime-category and NCRB-head values require explicit reporting rather than interpretation as evidence of dissimilarity.

The manuscript does not claim real-world crime statistics, real-world investigative effectiveness, common offender identity from shared identifiers, campaign membership from proximity or network communities, demographic vulnerability or susceptibility, or a new final numerical fusion strategy. Exploratory workbench outputs are not evaluated benchmark results.

## 8. Conclusion

LinkageX V3 provides a frozen synthetic benchmark and reproducible evaluation protocol for studying complaint retrieval and spatiotemporal analysis. On this benchmark, the identifier→BM25 cascade outperformed identifier-only retrieval on Precision@10, Recall@10, and MRR, with paired intervals excluding zero under both bootstrap schemes. Behaviour+communication and multi-signal RRF did not improve on the cascade. Geo and ST-DBSCAN exhibited substantial over-merging, and adding a seven-day window produced only a modest precision improvement with a slight recall decrease.

These findings are defensible only within the synthetic benchmark and its documented limitations. They do not establish real-world investigative effectiveness, offender identity, campaign membership, or demographic vulnerability. Future validation should use independent human annotation, explicitly defined candidate-pool protocols, parameter-sensitivity analyses, and real-world evidence without changing the frozen V3 artifacts.

## 9. Reproducibility and Data Availability

The frozen repository is `FizaPeerkhan/linkagex-v3`. The manuscript baseline is merge commit `92742c579e3e623a33d00bfac1da84fc2087ba2c` (PR #9). `V3_METHODOLOGY_FREEZE.md` records the frozen artifact inventory and SHA-256 hashes; `RESULTS_AND_EVALUATION_V3.md` records the complete evaluation tables and interpretation boundaries.

The frozen baseline can be reproduced with `python3 evaluation/run_evaluation.py` from the repository root. The command and baseline commit were verified against the frozen repository, and an isolated execution reproduced `EVALUATION_REPORT.md`, `retrieval_metrics_by_query.csv`, and `clustering_assignments.csv` byte-for-byte. The script writes evaluation outputs, so an isolated copy should be used when preserving committed outputs. Query bootstrap seed 42 and campaign-cluster bootstrap seed 43 each use 1,000 resamples. At the implementation freeze, the executable feature audit and negative self-test passed, 20 focused workbench tests passed, and the complete exploratory notebook executed on all 5,000 V3 rows. No CI checks were configured; these were local/manual validations.

## References

[1] Fellegi, I. P., & Sunter, A. B. (1969). “A Theory for Record Linkage.” *Journal of the American Statistical Association*, 64(328). [DOI](https://doi.org/10.1080/01621459.1969.10501049).

[2] Robertson, S., & Zaragoza, H. (2009). “The Probabilistic Relevance Framework: BM25 and Beyond.” *Foundations and Trends in Information Retrieval*, 3(4). [DOI](https://doi.org/10.1561/1500000019).

[3] Ester, M., Kriegel, H.-P., Sander, J., & Xu, X. (1996). “A Density-Based Algorithm for Discovering Clusters in Large Spatial Databases with Noise.” *KDD-96*. [AAAI paper](https://cdn.aaai.org/KDD/1996/KDD96-037.pdf).

[4] Cormack, G. V., Clarke, C. L. A., & Buettcher, S. (2009). “Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning methods.” *SIGIR ’09*. [DOI](https://doi.org/10.1145/1571941.1572114).
