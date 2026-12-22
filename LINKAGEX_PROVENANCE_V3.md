# LinkageX V3 — Ground-Truth Provenance Statement

## Purpose
This document records exactly how the complaints and relationship labels in the V3
deliverables were produced. It exists so the benchmark's ground-truth provenance and
its limitations can be described honestly before the research methodology is frozen.

## Sources
| Source | Description | Provenance status |
|---|---|---|
| V2 master (1,020 records) | User-provided baseline | Original generation method not documented in this project; treated as a frozen baseline |
| V2 pairwise annotations (2,639 pairs) | User-provided baseline | Same as above |
| Intermediate XLSX files | Produced earlier in this project | See below |
| V3 CSV deliverables | Current research dataset | See below |

## How the 3,980 new complaints were produced
- **Generation design by Mistral AI:** a donor-based transformation procedure — sample a
  donor complaint of the same crime subcategory, replace digital identifiers, amounts,
  dates/times and locations with fresh synthetic values, and assemble designed scenario
  groups (campaigns, behaviour groups, shared-identifier groups, hard negatives).
- **Record-level production by deterministic code** executing that design. No free-form
  AI text was generated per record; complaint narratives are transformed donor narratives
  with substituted values.
- Scenario and campaign structure (campaign IDs, group membership, identifier
  reuse/rotation) was designed by Mistral AI and materialised by the same deterministic code.

## How labels were assigned
- **All V3 relationship labels and flags were assigned by deterministic code, not by AI
  labelling:**
  - Campaign, behaviour and identifier positive pairs were derived from designed group
    membership created by the generation code.
  - Relationship flags (shared identifier types; temporal, geographical, communication,
    crime-category and behavioural relationships) are deterministic derivations from
    master fields using the rules in the schema changelog.
  - New context pairs (`SPATIOTEMPORALLY_RELATED`, `COMMUNICATION_SIMILAR`) were sampled
    and labelled by deterministic code.
  - Attack patterns, spatiotemporal clusters and splits were produced by deterministic
    mappings/algorithms; pattern definitions were designed with AI assistance.
- The **rules** for these derivations were proposed with AI assistance (partly inferred
  from V2 conventions); their **application** was deterministic and is reproducible from
  the shipped code.

## Derived master fields
All 11 added feature fields are deterministic derivations from existing fields (see the
schema changelog). `reported_vulnerability_factors` is constant `NOT_REPORTED` by design;
no vulnerability labels were generated.

## Validation and review
- 28 deterministic automated validation checks were run and passed (see the dataset report).
- **No human review or manual annotation has been performed yet.** The V3 annotation
  columns remain empty. If human review or annotation is performed later, provenance for
  those items changes accordingly.

## Mapping to provenance categories
| Category | Applies to |
|---|---|
| 1. Mistral generated the complaints and the relationship labels | Does **not** apply to V3 label assignment — labels were code-assigned. It applies only to the *design* of the generation and labelling rules |
| 2. Mistral designed the complaints while separate deterministic code assigned the labels | Closest match for the 3,980 new complaints and all V3 labels |
| 3. Mistral generation, followed by deterministic validation or human review | Partially met: deterministic validation is done; **human review is still pending** |
| V2 baseline records and labels | Provenance undocumented in this project; user-provided frozen baseline |

## Limitations
- **Donor-template reuse:** new narratives are transformations of existing donor records,
  so template similarity exists across records.
- **V2 baseline provenance** is not documented in this project and should be established
  separately if required.
- Geographic coordinates are approximate city-level values, not precise locations.
- Labels are synthetic design annotations, not expert annotations; no human review yet.

## Methodology stance (agreed before freezing)
- Digital identifiers are the **primary evidence dimension** for complaint linkage.
- Behavioural, communication, crime-category and spatiotemporal signals are **supporting
  dimensions**.
- **No numerical weights or score-fusion strategy are chosen yet.** Annotation provenance
  is established first; alternative scoring strategies will then be compared experimentally.
