# LinkageX V3 — Schema Changelog

## Baseline preserved
All 56 V2 master columns and the 2 existing V3 annotation columns
(`reported_digital_identifiers`, `psychological_manipulation_tactics`) are preserved
with unchanged names and meanings. No existing column was renamed, deleted or retyped.
The original 1,020 records keep their original values in all preserved columns.

## Added master fields (11)
| Field | Type | Derivation / rule |
|---|---|---|
| incident_date | date (YYYY-MM-DD) | Date of `incident_start_timestamp` (Asia/Kolkata) |
| incident_time_of_day | category | Morning 05-12, Afternoon 12-17, Evening 17-21, Night 21-05, from incident start |
| incident_duration_minutes | integer | `incident_end_timestamp` - `incident_start_timestamp` in minutes |
| incident_latitude / incident_longitude | float | Approximate city-level coordinates only; no exact addresses or victim coordinates |
| primary_communication_channel | category | First entry of the existing `communication_channel` list |
| communication_sequence | string | Ordered channels joined with `->`, e.g. `PHONE_CALL->WHATSAPP->WEBSITE` |
| reported_targeting_method | text | The scenario's `deception_method` (how the victim was approached); `NOT_REPORTED` for non-cybercrime rows |
| reported_victim_exposure_context | category | Derived from channels: ONLINE_PLATFORM / PHONE_OR_SMS / DIGITAL_SERVICE / NOT_REPORTED |
| reported_vulnerability_factors | category | `NOT_REPORTED` for all rows — no vulnerability is inferred without explicit scenario evidence |
| victim_interaction_context | category | LOSS_INCURRED / DETECTED_BEFORE_LOSS / NOT_REPORTED, derived from amount lost and victim actions |

## Communication channel mapping
Existing `communication_channel` is retained as the all-channels list (per agreed decision,
no duplicate `all_communication_channels` column was added). Token mapping to research categories:
PHONE_CALL->Phone call, VIDEO_CALL->Video call, SMS->SMS, WHATSAPP->WhatsApp, TELEGRAM->Telegram,
EMAIL->Email, SOCIAL_MEDIA->Social media, MARKETPLACE_CHAT->Social media (marketplace),
WEBSITE->Website, MOBILE_APP->Mobile application, UPI_APP->Mobile application (payment),
REMOTE_ACCESS_APP->Other digital communication, CLOUD_STORAGE->Other digital communication,
LOCAL_NETWORK->Other digital communication.

## Ground-truth files (evaluation only, never model inputs)
- Campaign GT: complaint_id, ground_truth_campaign_id, synthetic_scenario_id, attack_pattern_id.
- Attack-pattern GT: complaint_id, attack_pattern_id, attack_pattern_description.
  Patterns group related subcategories across unrelated campaigns (e.g. PATTERN_BANK_IMPERSONATION).
- Spatiotemporal clusters: complaint_id, spatiotemporal_cluster_id, cluster_scenario_description,
  geographical_relationship, temporal_relationship, relevant_crime_category.
  Clusters are 14-day windows per city/metro and are independent of campaign membership.
- Pairwise GT: all 14 existing columns preserved, plus behavioural_relationship,
  temporal_relationship, geographical_relationship, communication_relationship,
  crime_category_relationship, evidence_description, annotation_confidence.
  New labels: SPATIOTEMPORALLY_RELATED, COMMUNICATION_SIMILAR. Unannotated pairs remain UNJUDGED.

## Pairwise relationship derivations
- temporal_relationship: incident starts within 7 days of each other.
- geographical_relationship: haversine distance <= 50 km using approximate city coordinates.
- communication_relationship: at least one shared channel.
- crime_category_relationship: same crime_category.
- behavioural_relationship: same attack_pattern_id or identical non-empty behavioural_tags.
- annotation_confidence: RELATED_BY_DESIGN 0.99, IDENTIFIER_ASSOCIATED 0.95,
  NON_CYBERCRIME_HARD_NEGATIVE 0.95, NO_DIRECT_LINKAGE 0.90, BEHAVIOURALLY_SIMILAR 0.90,
  SPATIOTEMPORALLY_RELATED / COMMUNICATION_SIMILAR 0.85, REQUIRES_REVIEW 0.60.

## Splits
Grouped by campaign for campaign complaints and by attack pattern / non-cybercrime template
for all others, so no campaign or template appears in more than one split (70/15/15).

## Geography changes in new records
Navi Mumbai was added alongside Mumbai and Thane (120 new complaints relocated to Navi Mumbai,
with narrative text patched consistently). Coordinates are approximate city-level only.
