# LinkageX V3 — Dataset Report

Synthetic research dataset. All records are synthetic and must not be presented as real-world crime statistics.

## File inventory
| File | Contents |
|---|---|
| LINKAGEX_MASTER_CASES_V3.csv | 5,000 complaints x 69 columns (58 preserved + 11 new feature fields) |
| LINKAGEX_PAIRWISE_GROUND_TRUTH_V3.csv | 8,219 annotated pairs x 21 columns |
| LINKAGEX_CAMPAIGN_GROUND_TRUTH_V3.csv | Campaign, scenario and attack-pattern ids for all 5,000 complaints |
| LINKAGEX_SPATIOTEMPORAL_CLUSTERS_V3.csv | 480 clusters covering the 3,980 new complaints |
| LINKAGEX_ATTACK_PATTERN_GROUND_TRUTH_V3.csv | 13 attack patterns mapped to complaints |
| LINKAGEX_SPLITS_V3.csv | Leakage-aware train/validation/test assignments |
| LINKAGEX_SCHEMA_CHANGELOG_V3.md | Old-to-new schema mapping and derivation rules |

## Schema
- Preserved columns: all 56 V2 columns plus the 2 V3 annotation columns (58 total), unchanged in name and meaning.
- Added feature fields (11): incident_date, incident_time_of_day, incident_duration_minutes, incident_latitude, incident_longitude, primary_communication_channel, communication_sequence, reported_targeting_method, reported_victim_exposure_context, reported_vulnerability_factors, victim_interaction_context.
- Ground-truth fields (attack_pattern_id, spatiotemporal_cluster_id, pairwise relationship columns) live only in the annotation files, never as master model features. The legacy ground_truth_campaign_id and synthetic_scenario_id columns are preserved for compatibility and are evaluation-only.

## Distributions
### Crime category
| Value | Count |
|---|---|
| FINANCIAL_CYBER_FRAUD | 2081 |
| IDENTITY_AND_IMPERSONATION | 574 |
| SOCIAL_MEDIA_AND_ACCOUNT_ABUSE | 569 |
| PHISHING_AND_ACCOUNT_COMPROMISE | 544 |
| CYBER_HARASSMENT_AND_BLACKMAIL | 437 |
| OTHER_CYBERCRIME | 424 |
| DATA_AND_PRIVACY_OFFENCES | 331 |
| NON_CYBERCRIME | 40 |
### Top subcategories
| Value | Count |
|---|---|
| ONLINE_SHOPPING_FRAUD | 221 |
| BANK_KYC_PHISHING_FRAUD | 216 |
| JOB_FRAUD | 216 |
| SMS_PHISHING | 192 |
| FAKE_CUSTOMER_CARE_FRAUD | 180 |
| FAKE_LOAN_ADVANCE_FEE_FRAUD | 171 |
| UTILITY_BILL_DISCONNECTION_SCAM | 169 |
| UPI_FRAUD | 168 |
| OTHER_FINANCIAL_CYBER_FRAUD | 159 |
| SEXTORTION | 156 |
### Scenario groups (rows)
| Value | Count |
|---|---|
| SCENARIO_D | 2122 |
| SCENARIO_A | 1779 |
| SCENARIO_B | 674 |
| SCENARIO_C | 385 |
| SCENARIO_HN | 40 |
### Campaigns
373 campaigns; size distribution: {3: 125, 8: 22, 7: 38, 4: 37, 5: 92, 6: 59}
### Languages
| Value | Count |
|---|---|
| English | 3708 |
| Hinglish | 1292 |
### Victim age groups
| Value | Count |
|---|---|
| 46_60 | 1035 |
| 26_35 | 951 |
| 36_45 | 864 |
| 18_25 | 688 |
| ABOVE_60 | 585 |
| NOT_APPLICABLE | 489 |
| UNKNOWN | 388 |
### Communication channels (mentions)
| Value | Count |
|---|---|
| PHONE_CALL | 2048 |
| SOCIAL_MEDIA | 1316 |
| WHATSAPP | 1199 |
| EMAIL | 986 |
| WEBSITE | 961 |
| SMS | 887 |
| TELEGRAM | 419 |
| MOBILE_APP | 377 |
| VIDEO_CALL | 330 |
| UPI_APP | 253 |
| LOCAL_NETWORK | 203 |
| REMOTE_ACCESS_APP | 180 |
| MARKETPLACE_CHAT | 170 |
| CLOUD_STORAGE | 89 |
### Incident states (top 10)
| Value | Count |
|---|---|
| Maharashtra | 613 |
| Uttar Pradesh | 397 |
| Gujarat | 394 |
| Rajasthan | 324 |
| Karnataka | 314 |
| Tamil Nadu | 308 |
| Kerala | 300 |
| West Bengal | 224 |
| Bihar | 214 |
| Punjab | 214 |

## Annotation coverage
- Pairwise labels: {'IDENTIFIER_ASSOCIATED': 238, 'BEHAVIOURALLY_SIMILAR': 853, 'RELATED_BY_DESIGN': 3816, 'NON_CYBERCRIME_HARD_NEGATIVE': 400, 'NO_DIRECT_LINKAGE': 2300, 'REQUIRES_REVIEW': 12, 'SPATIOTEMPORALLY_RELATED': 300, 'COMMUNICATION_SIMILAR': 300}
- Spatiotemporal clusters: 480 clusters covering all 3,980 new complaints (original 1,020 rows are not clustered)
- Attack patterns: 13 patterns; 4960 complaints mapped
- Splits: {'train': 3500, 'validation': 750, 'test': 750} (70/15/15), grouped by campaign (campaign rows) and attack pattern / non-cybercrime template (other rows)

## Validation results
| Check | Result | Detail |
|---|---|---|
| master shape | PASS | 5000 rows x 69 cols |
| unique sequential complaint ids | PASS |  |
| no GT cluster/pattern columns in master features | PASS |  |
| original 1020 rows: all 58 original columns unchanged | PASS |  |
| chronology start<=end<=complaint | PASS | 0 violations |
| incident_duration_minutes consistent | PASS | 0 mismatches |
| incident_date matches start timestamp | PASS |  |
| coordinates within India bounds | PASS | 0 bad |
| incident_state values valid | PASS | 0 bad |
| Navi Mumbai represented | PASS | 120 complaints |
| victim contact never listed as attacker identifier | PASS | 0 leaks |
| no manufactured vulnerability labels | PASS | {'NOT_REPORTED': 5000} |
| pairwise shape | PASS | 8219 pairs x 21 cols |
| pair_id sequential | PASS |  |
| no duplicate pairs | PASS |  |
| all pair complaint refs exist | PASS |  |
| a<b ordering | PASS |  |
| new context labels present | PASS | {'IDENTIFIER_ASSOCIATED': 238, 'BEHAVIOURALLY_SIMILAR': 853, 'RELATED_BY_DESIGN': 3816, 'NON_CYBERCRIME_HARD_NEGATIVE': 400, 'NO_DIRECT_LINKAGE': 2300, 'REQUIRES_REVIEW': 12, 'SPATIOTEMPORALLY_RELATED': 300, 'COMMUNICATION_SIMILAR': 300} |
| relationship columns boolean | PASS | 0 bad |
| annotation_confidence in [0,1] | PASS |  |
| cluster refs valid | PASS |  |
| one cluster per complaint | PASS |  |
| cluster count | PASS | 480 clusters, 3980 complaints |
| campaign GT covers all complaints | PASS |  |
| attack pattern refs valid | PASS |  |
| splits cover all complaints exactly once | PASS |  |
| split sizes 3500/750/750 | PASS | {'train': 3500, 'validation': 750, 'test': 750} |
| no campaign across splits | PASS | 0 leaking campaigns |
| no attack-pattern template across splits (non-campaign rows) | PASS | 0 leaking patterns |

## Research constraints enforced
- All records are synthetic; no real-world crime statistics are claimed.
- Shared identifiers do not prove common offender identity; proximity does not prove a campaign relationship.
- No demographic vulnerability labels were generated (reported_vulnerability_factors = NOT_REPORTED throughout); victim-profile outputs support association analysis only, not population-level risk claims.
- Unannotated pairs are UNJUDGED, not negative; only sampled negatives are labelled NO_DIRECT_LINKAGE / NON_CYBERCRIME_HARD_NEGATIVE.
- Ground-truth fields are excluded from master model features; splits are grouped to prevent campaign and template leakage.

## Known limitations
- 55 original rows have ncrb_crime_head empty; 20 non-cybercrime rows have no crime category/subcategory by design.
- victim_email is empty for 73% of original rows (by design).
- 2 original rows contain narrative dates that differ from structured timestamps; this source noise is preserved, not propagated.
- Original language coverage is English and Hinglish only.
- Spatiotemporal clusters cover new complaints only; original rows can be clustered in a later iteration.
- The intermediate XLSX files already in the repository are unchanged; this V3 CSV set is a separate deliverable.
