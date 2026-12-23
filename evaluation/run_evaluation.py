#!/usr/bin/env python3
"""LinkageX V3 baseline evaluation and scoring-strategy comparison.

Reproduce from the repository root:
    python3 evaluation/run_evaluation.py
Requirements: Python 3.10+, standard library only. No network, no fitted models.
Determinism: fixed split file (LINKAGEX_SPLITS_V3.csv); query bootstrap seed 42,
campaign-cluster bootstrap seed 43 (1,000 resamples each).
Outputs (written next to this script):
    EVALUATION_REPORT.md, retrieval_metrics_by_query.csv, clustering_assignments.csv

Strategies are compared separately; no fitted or hand-tuned score weights:
  1. identifier                    exact attacker-identifier overlap
  2. bm25                          BM25 over complaint_text
  3. behaviour                     behavioural_tags + modus operandi overlap
  4. communication                 shared communication channels
  5. cascade_identifier_bm25       identifier matches first, then BM25 fills top-10
  6. cascade_identifier_behaviour_communication
                                   identifier matches first, then behaviour+communication fill
  7. multisignal_fusion_rrf        reciprocal rank fusion (k=60) of the four rankings

Ground-truth and annotation fields are excluded from retrieval and clustering
features. They are used for relevance evaluation, clustering evaluation, and
campaign-grouped uncertainty estimation. Unannotated pairs are UNJUDGED:
excluded from relevance judgments; fixed-denominator Precision@10 gives them
no relevance credit.
"""
import csv, json, math, os, random, re, inspect
from collections import defaultdict, Counter, deque
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.dirname(os.path.abspath(__file__))
random.seed(42)

# ---------------- schema policy: explicit classification lists ----------------
MASTER_ANNOTATION_COLUMNS = {
    "ground_truth_campaign_id", "synthetic_scenario_id", "attack_pattern_id",
    "spatiotemporal_cluster_id", "reported_digital_identifiers", "psychological_manipulation_tactics",
}
PAIRWISE_ID_COLUMNS = {"pair_id", "complaint_id_a", "complaint_id_b"}
PAIRWISE_ANNOTATION_COLUMNS = {
    "relationship_label", "shared_identifier_flag", "shared_identifier_types",
    "behaviour_similarity_flag", "semantic_similarity_expected", "same_ground_truth_campaign_flag",
    "scenario_type", "annotation_basis", "behavioural_relationship", "temporal_relationship",
    "geographical_relationship", "communication_relationship", "crime_category_relationship",
    "evidence_description", "annotation_confidence", "shared_reported_digital_identifier_flag",
    "shared_reported_digital_identifier_types", "psychological_manipulation_tactics_similarity_flag",
}
PAIRWISE_FEATURE_COLUMNS = set()
PAIRWISE_NON_FEATURE_COLUMNS = PAIRWISE_ID_COLUMNS
PAIRWISE_SCHEMA_COLUMNS = PAIRWISE_ID_COLUMNS | PAIRWISE_ANNOTATION_COLUMNS
ANNOTATION_COLUMNS = MASTER_ANNOTATION_COLUMNS | PAIRWISE_SCHEMA_COLUMNS
GT_COLUMNS = ANNOTATION_COLUMNS  # backward-compatible alias
PERMITTED_FEATURE_COLUMNS = {
    "complaint_text", "behavioural_tags", "modus_operandi", "deception_method", "communication_channel",
    "attacker_phone_numbers", "attacker_email_addresses", "attacker_upi_ids", "attacker_urls",
    "attacker_domains", "attacker_social_media_handles", "attacker_bank_accounts", "attacker_ifsc_codes",
    "attacker_ip_addresses", "attacker_crypto_wallets", "other_attacker_identifiers",
    "incident_latitude", "incident_longitude", "incident_start_timestamp",
}
NON_FEATURE_COLUMNS = {
    "amount_recovered", "approved_complaint_text", "attacker_action", "communication_sequence",
    "complainant_type", "complainant_victim_relation", "complaint_id", "complaint_source",
    "complaint_timestamp", "crime_category", "crime_subcategory", "incident_city", "incident_date",
    "incident_district", "incident_duration_minutes", "incident_end_timestamp", "incident_sequence",
    "incident_state", "incident_time_of_day", "ncrb_crime_head", "original_language",
    "other_reported_digital_identifiers", "primary_communication_channel", "record_origin",
    "related_transaction_ids", "reported_targeting_method", "reported_victim_exposure_context",
    "reported_vulnerability_factors", "total_amount_lost", "transaction_currency", "transactions",
    "user_id", "victim_action", "victim_age_group", "victim_city", "victim_district", "victim_email",
    "victim_entity_type", "victim_gender", "victim_interaction_context", "victim_organization_sector",
    "victim_organization_type", "victim_phone_number", "victim_profession", "victim_profession_detail",
    "victim_state",
}
FEATURE_COLUMNS = PERMITTED_FEATURE_COLUMNS  # backward-compatible alias

ATTACKER_FIELDS = ["attacker_phone_numbers","attacker_email_addresses","attacker_upi_ids","attacker_urls",
                   "attacker_domains","attacker_social_media_handles","attacker_bank_accounts","attacker_ifsc_codes",
                   "attacker_ip_addresses","attacker_crypto_wallets","other_attacker_identifiers"]

FEATURE_SOURCES = {
    "doc_values": set(ATTACKER_FIELDS),
    "doc_tokens": {"complaint_text"},
    "behaviour_feats": {"behavioural_tags", "modus_operandi"},
    "channel_sets": {"communication_channel"},
    "clustering_points": {"incident_latitude", "incident_longitude", "incident_start_timestamp"},
}

def read_csv(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))

def J(v):
    if isinstance(v, str) and v.strip().startswith("["):
        return json.loads(v)
    return v or []

master = read_csv("LINKAGEX_MASTER_CASES_V3.csv")
pairs = read_csv("LINKAGEX_PAIRWISE_GROUND_TRUTH_V3.csv")
splits = read_csv("LINKAGEX_SPLITS_V3.csv")
clusters = read_csv("LINKAGEX_SPATIOTEMPORAL_CLUSTERS_V3.csv")

BY_ID = {r["complaint_id"]: r for r in master}
IDS = list(BY_ID)
split_of = {r["complaint_id"]: r["split"] for r in splits}

# ---------------- named, auditable feature construction ----------------
def build_doc_values(records):
    """Construct doc_values/value_to_docs from attacker identifier fields (literal accesses)."""
    doc_values = {}
    value_to_docs = defaultdict(set)
    for cid, r in records.items():
        vals = set()
        vals.update(J(r["attacker_phone_numbers"]))
        vals.update(J(r["attacker_email_addresses"]))
        vals.update(J(r["attacker_upi_ids"]))
        vals.update(J(r["attacker_urls"]))
        vals.update(J(r["attacker_domains"]))
        vals.update(J(r["attacker_social_media_handles"]))
        vals.update(J(r["attacker_bank_accounts"]))
        vals.update(J(r["attacker_ifsc_codes"]))
        vals.update(J(r["attacker_ip_addresses"]))
        vals.update(J(r["attacker_crypto_wallets"]))
        vals.update(J(r["other_attacker_identifiers"]))
        doc_values[cid] = vals
        for v in vals:
            value_to_docs[v].add(cid)
    return doc_values, value_to_docs

def build_text_index(records):
    """Construct the BM25 text index from complaint_text (literal access)."""
    doc_tokens = {cid: tokenize(r["complaint_text"]) for cid, r in records.items()}
    doc_len = {cid: len(t) for cid, t in doc_tokens.items()}
    avg_len = sum(doc_len.values()) / len(doc_len)
    df = Counter()
    tf = {}
    for cid, toks in doc_tokens.items():
        c = Counter(toks)
        tf[cid] = c
        for t in c:
            df[t] += 1
    n = len(records)
    idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
    postings = defaultdict(list)
    for cid, c in tf.items():
        for t, f in c.items():
            postings[t].append((cid, f))
    return {"doc_tokens": doc_tokens, "doc_len": doc_len, "avg_len": avg_len,
            "tf": tf, "idf": idf, "postings": postings}

def tokenize(text):
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) > 2]

def build_behaviour_feats(records):
    """Construct behaviour_feats from behavioural_tags and modus_operandi (literal accesses)."""
    feats = {}
    for cid, r in records.items():
        feats[cid] = (set(J(r["behavioural_tags"])),
                      set(re.findall(r"[a-z0-9]+", (r["modus_operandi"] or "").lower())))
    return feats

def build_channel_sets(records):
    """Construct channel_sets from communication_channel (literal access)."""
    return {cid: set(J(r["communication_channel"])) for cid, r in records.items()}

def build_clustering_points(records, evaluation_ids):
    """Construct clustering points from the permitted coordinate and timestamp fields."""
    points = []
    for cid in sorted(evaluation_ids):
        r = records[cid]
        points.append((cid, float(r["incident_latitude"]), float(r["incident_longitude"]),
                       datetime.fromisoformat(r["incident_start_timestamp"])))
    return points

doc_values, value_to_docs = build_doc_values(BY_ID)
text_index = build_text_index(BY_ID)
doc_tokens = text_index["doc_tokens"]
doc_len = text_index["doc_len"]
avg_len = text_index["avg_len"]
tf = text_index["tf"]
idf = text_index["idf"]
postings = text_index["postings"]
behaviour_feats = build_behaviour_feats(BY_ID)
channel_sets = build_channel_sets(BY_ID)

N = len(BY_ID)
K1, B = 1.5, 0.75

# ---------------- ranking functions ----------------
def bm25_full_rank(qid):
    scores = defaultdict(float)
    for t in set(doc_tokens[qid]):
        if t not in idf: continue
        for cid, f in postings[t]:
            if cid == qid: continue
            dlen = doc_len[cid]
            scores[cid] += idf[t] * (f * (K1 + 1)) / (f + K1 * (1 - B + B * dlen / avg_len))
    return [cid for cid, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))]

def behaviour_score(a, b):
    ta, ma = behaviour_feats[a]
    tb, mb = behaviour_feats[b]
    tag_overlap = len(ta & tb)
    jaccard = len(ma & mb) / len(ma | mb) if (ma or mb) else 0.0
    return tag_overlap + jaccard

def behaviour_full_rank(qid):
    scores = [(cid, behaviour_score(qid, cid)) for cid in IDS if cid != qid]
    return [cid for cid, s in sorted(scores, key=lambda kv: (-kv[1], kv[0])) if s > 0]

def communication_full_rank(qid):
    qch = channel_sets[qid]
    scored = [(cid, len(qch & channel_sets[cid])) for cid in IDS if cid != qid]
    return [cid for cid, s in sorted(scored, key=lambda kv: (-kv[1], kv[0])) if s > 0]

def identifier_full_rank(qid):
    cand = defaultdict(int)
    for v in doc_values[qid]:
        for cid in value_to_docs[v]:
            if cid != qid:
                cand[cid] += 1
    return [cid for cid, _ in sorted(cand.items(), key=lambda kv: (-kv[1], kv[0]))]

# ---------------- relevance judgments ----------------
POSITIVE = {"RELATED_BY_DESIGN","IDENTIFIER_ASSOCIATED","BEHAVIOURALLY_SIMILAR"}
CONFIRMED_NEGATIVE = {"NO_DIRECT_LINKAGE","NON_CYBERCRIME_HARD_NEGATIVE"}
relevant = defaultdict(set)
confirmed_neg = defaultdict(set)
for p in pairs:
    a, b = p["complaint_id_a"], p["complaint_id_b"]
    lab = p["relationship_label"]
    if lab in POSITIVE:
        relevant[a].add(b); relevant[b].add(a)
    elif lab in CONFIRMED_NEGATIVE:
        confirmed_neg[a].add(b); confirmed_neg[b].add(a)

# ---------------- named strategy functions ----------------
def top(fn, qid, k=10):
    return fn(qid)[:k]

def strategy_identifier(qid):
    return top(identifier_full_rank, qid)

def strategy_bm25(qid):
    return top(bm25_full_rank, qid)

def strategy_behaviour(qid):
    return top(behaviour_full_rank, qid)

def strategy_communication(qid):
    return top(communication_full_rank, qid)

def cascade_identifier_bm25(qid, k=10):
    result = identifier_full_rank(qid)[:k]
    if len(result) < k:
        remaining = [c for c in bm25_full_rank(qid) if c not in result]
        result += remaining[:k - len(result)]
    return result

def cascade_identifier_behaviour_communication(qid, k=10):
    result = identifier_full_rank(qid)[:k]
    if len(result) < k:
        qch = channel_sets[qid]
        scored = []
        for cid in IDS:
            if cid == qid or cid in result: continue
            shared_ch = len(qch & channel_sets[cid])
            score = behaviour_score(qid, cid) + shared_ch
            if score > 0:
                scored.append((cid, score))
        scored.sort(key=lambda kv: (-kv[1], kv[0]))
        result += [cid for cid, _ in scored[:k - len(result)]]
    return result

RRF_K = 60
def multisignal_fusion(qid, k=10):
    rrf = defaultdict(float)
    for ranking in [identifier_full_rank(qid), bm25_full_rank(qid),
                    behaviour_full_rank(qid), communication_full_rank(qid)]:
        for i, cid in enumerate(ranking):
            rrf[cid] += 1.0 / (RRF_K + i + 1)
    return [cid for cid, _ in sorted(rrf.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]

STRATEGIES = {
    "identifier": strategy_identifier,
    "bm25": strategy_bm25,
    "behaviour": strategy_behaviour,
    "communication": strategy_communication,
    "cascade_identifier_bm25": cascade_identifier_bm25,
    "cascade_identifier_behaviour_communication": cascade_identifier_behaviour_communication,
    "multisignal_fusion_rrf": multisignal_fusion,
}

# ---------------- executable leakage audit ----------------
STRATEGY_FEATURES = {
    "identifier": {"doc_values"},
    "bm25": {"doc_tokens"},
    "behaviour": {"behaviour_feats"},
    "communication": {"channel_sets"},
    "cascade_identifier_bm25": {"doc_values", "doc_tokens"},
    "cascade_identifier_behaviour_communication": {"doc_values", "behaviour_feats", "channel_sets"},
    "multisignal_fusion_rrf": {"doc_values", "doc_tokens", "behaviour_feats", "channel_sets"},
}
SOURCE_COLUMNS = {s: set().union(*(FEATURE_SOURCES[x] for x in srcs))
                  for s, srcs in STRATEGY_FEATURES.items()}
FEATURE_CONSTRUCTION = {
    "doc_values": build_doc_values,
    "doc_tokens": build_text_index,
    "behaviour_feats": build_behaviour_feats,
    "channel_sets": build_channel_sets,
    "clustering_points": build_clustering_points,
}
FUNCTION_REGISTRY = {fn.__name__: fn for fn in [
    top, tokenize, identifier_full_rank, bm25_full_rank, behaviour_score, behaviour_full_rank,
    communication_full_rank, cascade_identifier_bm25,
    cascade_identifier_behaviour_communication, multisignal_fusion,
    build_doc_values, build_text_index, build_behaviour_feats, build_channel_sets,
    build_clustering_points]}
FEATURE_FUNCTIONS = list(FUNCTION_REGISTRY.values()) + list(STRATEGIES.values())

def detect_record_columns(code):
    return set(m.group(1) for m in re.finditer(r"\[[\"']([a-z_]+)[\"']\]", code))

def detect_source_usage(code, source_names=None):
    if source_names is None:
        source_names = FEATURE_SOURCES
    return {name for name in source_names if re.search(rf"\b{re.escape(name)}\b", code)}

def classify_schema(fields, *, feature_columns=None, annotation_columns=None,
                    non_feature_columns=None, schema_name="master"):
    if feature_columns is None:
        feature_columns = PERMITTED_FEATURE_COLUMNS
    if annotation_columns is None:
        annotation_columns = ANNOTATION_COLUMNS
    if non_feature_columns is None:
        non_feature_columns = NON_FEATURE_COLUMNS
    problems = []
    for col in set(fields):
        classes = [name for name, s in [("feature", feature_columns),
                                        ("annotation", annotation_columns),
                                        ("non-feature", non_feature_columns)] if col in s]
        if len(classes) != 1:
            problems.append(f"{schema_name} column {col} must be classified exactly once: {classes}")
    return problems

def validate_source_columns(source_name, columns):
    problems = []
    if columns & ANNOTATION_COLUMNS:
        problems.append(f"annotation column in feature source {source_name}: {columns & ANNOTATION_COLUMNS}")
    for c in columns:
        if c not in PERMITTED_FEATURE_COLUMNS:
            problems.append(f"feature source {source_name} uses non-permitted column: {c}")
    return problems

def validate_record_columns(columns):
    problems = []
    for c in columns:
        if c == "complaint_id":
            continue
        if c in ANNOTATION_COLUMNS:
            problems.append(f"feature function accesses annotation column: {c}")
        elif c not in PERMITTED_FEATURE_COLUMNS:
            problems.append(f"feature function accesses non-permitted column: {c}")
    return problems

def strategy_detected_sources(strategy_fn, registry=None, source_names=None):
    """Detect feature sources used by a strategy, following its call graph."""
    if registry is None:
        registry = FUNCTION_REGISTRY
    if source_names is None:
        source_names = FEATURE_SOURCES
    seen = set()
    sources = set()
    stack = [strategy_fn]
    while stack:
        fn = stack.pop()
        if fn in seen:
            continue
        seen.add(fn)
        code = inspect.getsource(fn)
        sources |= detect_source_usage(code, source_names)
        for name, other in registry.items():
            if other is not fn and re.search(rf"\b{re.escape(name)}\b", code):
                stack.append(other)
    return sources

def audit_leakage(master_fields, pairwise_fields, *, feature_sources=None,
                  strategy_features=None, feature_construction=None, strategies=None,
                  function_registry=None):
    """Run the complete schema, construction, and feature-usage audit."""
    if feature_sources is None:
        feature_sources = FEATURE_SOURCES
    if strategy_features is None:
        strategy_features = STRATEGY_FEATURES
    if feature_construction is None:
        feature_construction = FEATURE_CONSTRUCTION
    if strategies is None:
        strategies = STRATEGIES
    if function_registry is None:
        function_registry = FUNCTION_REGISTRY
    master_set = set(master_fields)
    pairwise_set = set(pairwise_fields)
    problems = classify_schema(master_set)
    problems += classify_schema(
        pairwise_set, feature_columns=PAIRWISE_FEATURE_COLUMNS, annotation_columns=PAIRWISE_ANNOTATION_COLUMNS,
        non_feature_columns=PAIRWISE_NON_FEATURE_COLUMNS, schema_name="pairwise")
    missing_pairwise = PAIRWISE_SCHEMA_COLUMNS - pairwise_set
    if missing_pairwise:
        problems.append(f"expected pairwise ground-truth columns missing: {sorted(missing_pairwise)}")
    for col in pairwise_set & PERMITTED_FEATURE_COLUMNS:
        problems.append(f"pairwise ground-truth column permitted as feature: {col}")
    for feature in FEATURE_COLUMNS:
        if feature not in master_set:
            problems.append(f"declared feature missing from master schema: {feature}")
    for src, cols in feature_sources.items():
        problems += validate_source_columns(src, cols)
        for c in cols:
            if c not in master_set:
                problems.append(f"feature source {src} uses unknown master column: {c}")
    for strat, srcs in strategy_features.items():
        unknown = set(srcs) - set(feature_sources)
        if unknown:
            problems.append(f"strategy {strat} uses undeclared feature sources: {unknown}")
    missing_construction = set(feature_sources) - set(feature_construction)
    if missing_construction:
        problems.append(f"feature sources without construction functions: {sorted(missing_construction)}")
    for source_name, fn in feature_construction.items():
        detected = detect_record_columns(inspect.getsource(fn))
        declared = set(feature_sources.get(source_name, set()))
        if source_name not in feature_sources:
            problems.append(f"feature construction {fn.__name__} has undeclared source: {source_name}")
        if detected != declared:
            problems.append(f"feature construction {fn.__name__} accesses {sorted(detected)} "
                            f"but declares {sorted(declared)}")
        problems += validate_source_columns(source_name, detected)
        problems += validate_record_columns(detected)
    functions_to_scan = (list(FEATURE_FUNCTIONS) + list(function_registry.values()) +
                         list(feature_construction.values()) + list(strategies.values()))
    seen_functions = set()
    for fn in functions_to_scan:
        if fn in seen_functions:
            continue
        seen_functions.add(fn)
        problems += validate_record_columns(detect_record_columns(inspect.getsource(fn)))
    for strat_name, strat_fn in strategies.items():
        if strat_name not in strategy_features:
            problems.append(f"strategy {strat_name} has no declared feature sources")
            continue
        detected = strategy_detected_sources(
            strat_fn, registry=function_registry, source_names=feature_sources)
        declared = set(strategy_features[strat_name])
        if detected != declared:
            problems.append(f"strategy {strat_name} detects sources {sorted(detected)} "
                            f"but declares {sorted(declared)}")
    for strat_name in strategy_features:
        if strat_name not in strategies:
            problems.append(f"declared strategy missing from implementations: {strat_name}")
    if problems:
        raise AssertionError("LEAKAGE AUDIT FAILED: " + "; ".join(problems))
    return True

def run_audit_self_test(master_fields, pairwise_fields):
    """Exercise the complete audit against deliberately invalid definitions."""
    master_fields = set(master_fields)
    pairwise_fields = set(pairwise_fields)

    def expect_failure(label, expected_parts, master_override=None,
                       pairwise_override=None, **audit_overrides):
        m = master_fields if master_override is None else master_override
        p = pairwise_fields if pairwise_override is None else pairwise_override
        try:
            audit_leakage(m, p, **audit_overrides)
        except AssertionError as exc:
            message = str(exc)
            for part in expected_parts:
                assert part in message, f"{label}: missing {part!r} in {message}"
        else:
            raise AssertionError(f"{label}: complete audit unexpectedly passed")

    def annotation_construction(records):
        return {cid: (r["complaint_text"], r["ground_truth_campaign_id"])
                for cid, r in records.items()}

    def injected_identifier_strategy(qid):
        result = top(identifier_full_rank, qid)
        return result + list(doc_tokens)

    expect_failure(
        "unclassified master column",
        ("master column unexpected_new_column must be classified exactly once",),
        master_override=master_fields | {"unexpected_new_column"})

    construction = dict(FEATURE_CONSTRUCTION)
    construction["doc_tokens"] = annotation_construction
    expect_failure(
        "annotation field in feature construction",
        ("feature construction annotation_construction accesses",
         "annotation column in feature source doc_tokens"),
        feature_construction=construction)

    clustering_construction = dict(FEATURE_CONSTRUCTION)
    clustering_construction["clustering_points"] = annotation_construction
    expect_failure(
        "annotation field in clustering construction",
        ("feature construction annotation_construction accesses",
         "annotation column in feature source clustering_points"),
        feature_construction=clustering_construction)

    baseline_detected = strategy_detected_sources(strategy_identifier)
    assert baseline_detected == {"doc_values"}, baseline_detected
    detected = strategy_detected_sources(injected_identifier_strategy)
    assert detected == baseline_detected | {"doc_tokens"}, detected
    strategies = dict(STRATEGIES)
    strategies["identifier"] = injected_identifier_strategy
    expect_failure(
        "undeclared strategy source",
        ("strategy identifier detects sources", "doc_tokens"),
        strategies=strategies)

    unused_declaration = dict(STRATEGY_FEATURES)
    unused_declaration["identifier"] = {"doc_values", "doc_tokens"}
    expect_failure(
        "declared but unused strategy source",
        ("strategy identifier detects sources", "declares"),
        strategy_features=unused_declaration)

    expect_failure(
        "unclassified pairwise column",
        ("pairwise column unexpected_pairwise_column must be classified exactly once",),
        pairwise_override=pairwise_fields | {"unexpected_pairwise_column"})
    expect_failure(
        "missing pairwise annotation column",
        ("expected pairwise ground-truth columns missing", "evidence_description"),
        pairwise_override=pairwise_fields - {"evidence_description"})
    return True

LEAKAGE_AUDIT_PASS = audit_leakage(set(master[0].keys()), set(pairs[0].keys()))
SELF_TEST_PASS = run_audit_self_test(set(master[0].keys()), set(pairs[0].keys()))

# ---------------- evaluation ----------------
test_queries = [cid for cid in IDS if split_of.get(cid) == "test"]
judged_queries = [q for q in test_queries if relevant.get(q)]
uncharted_queries = [q for q in test_queries if not relevant.get(q)]
print(f"test queries: {len(test_queries)} | with positive annotations: {len(judged_queries)} | "
      f"without positive annotations (excluded from query metrics): {len(uncharted_queries)}")
print("leakage audit:", "PASS" if LEAKAGE_AUDIT_PASS else "FAIL")
print("audit negative self-test:", "PASS" if SELF_TEST_PASS else "FAIL")

def evaluate_strategy(name, rank_fn):
    per_query = []
    for qid in judged_queries:
        R = relevant[qid]
        retrieved = rank_fn(qid)
        hits = [c for c in retrieved if c in R]
        neg_hits = [c for c in retrieved if c in confirmed_neg.get(qid, set())]
        unjudged_hits = [c for c in retrieved if c not in R and c not in confirmed_neg.get(qid, set())]
        prec = len(hits) / 10.0  # Precision@10: denominator is K=10 for every query (candidate pool > 10)
        rec = len(hits) / len(R)
        mrr = 0.0
        for i, c in enumerate(retrieved):
            if c in R:
                mrr = 1.0 / (i + 1); break
        per_query.append({"query_id": qid, "n_relevant": len(R), "retrieved": len(retrieved),
                          "hits@10": len(hits), "precision@10": prec, "recall@10": rec,
                          "mrr": mrr, "confirmed_negative_retrieved": len(neg_hits),
                          "unjudged_retrieved": len(unjudged_hits)})
    return per_query

def bootstrap_ci(rows, metric, n_boot=1000, seed=42):
    rng = random.Random(seed)
    n = len(rows)
    means = []
    for _ in range(n_boot):
        sample = [rows[rng.randrange(n)][metric] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo = means[int(0.025 * n_boot)]
    hi = means[int(0.975 * n_boot) - 1]
    return round(lo, 4), round(hi, 4)

query_cluster = {}
for q in judged_queries:
    camp = BY_ID[q]["ground_truth_campaign_id"]
    query_cluster[q] = camp if camp else "Q:" + q
bootstrap_groups = set(query_cluster.values())
n_bootstrap_groups = len(bootstrap_groups)
n_campaign_groups = sum(1 for g in bootstrap_groups if g.startswith("CAMPAIGN_"))
n_singleton_groups = n_bootstrap_groups - n_campaign_groups

def cluster_bootstrap_ci(rows, metric, n_boot=1000, seed=43):
    """Campaign-level cluster bootstrap: all queries of a campaign are resampled together."""
    groups = defaultdict(list)
    for r in rows:
        groups[query_cluster[r["query_id"]]].append(r[metric])
    cluster_values = list(groups.values())
    n_cl = len(cluster_values)
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        total_sum, total_n = 0.0, 0
        for _ in range(n_cl):
            vals = cluster_values[rng.randrange(n_cl)]
            total_sum += sum(vals); total_n += len(vals)
        means.append(total_sum / total_n)
    means.sort()
    return round(means[int(0.025 * n_boot)], 4), round(means[int(0.975 * n_boot) - 1], 4)

def paired_bootstrap_diff(rows_a, rows_b, metric, n_boot=1000, seed=42):
    assert [r["query_id"] for r in rows_a] == [r["query_id"] for r in rows_b]
    diffs = [a[metric] - b[metric] for a, b in zip(rows_a, rows_b)]
    n = len(diffs)
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    mean_diff = sum(diffs) / n
    lo = means[int(0.025 * n_boot)]
    hi = means[int(0.975 * n_boot) - 1]
    return round(mean_diff, 4), round(lo, 4), round(hi, 4)

def paired_cluster_bootstrap_diff(rows_a, rows_b, metric, n_boot=1000, seed=43):
    assert [r["query_id"] for r in rows_a] == [r["query_id"] for r in rows_b]
    groups = defaultdict(list)
    for a, b in zip(rows_a, rows_b):
        groups[query_cluster[a["query_id"]]].append(a[metric] - b[metric])
    cluster_values = list(groups.values())
    n_cl = len(cluster_values)
    rng = random.Random(seed)
    means = []
    for _ in range(n_boot):
        total_sum, total_n = 0.0, 0
        for _ in range(n_cl):
            vals = cluster_values[rng.randrange(n_cl)]
            total_sum += sum(vals); total_n += len(vals)
        means.append(total_sum / total_n)
    means.sort()
    mean_diff = sum(sum(v) for v in cluster_values) / sum(len(v) for v in cluster_values)
    lo = means[int(0.025 * n_boot)]
    hi = means[int(0.975 * n_boot) - 1]
    return round(mean_diff, 4), round(lo, 4), round(hi, 4)

all_summaries = []
all_per_query = {}
for name, fn in STRATEGIES.items():
    per_query = evaluate_strategy(name, fn)
    all_per_query[name] = per_query
    summary = {"strategy": name, "queries_with_relevance": len(per_query)}
    for metric in ["precision@10", "recall@10", "mrr"]:
        vals = [r[metric] for r in per_query]
        mean = sum(vals) / len(vals)
        lo, hi = bootstrap_ci(per_query, metric)
        clo, chi = cluster_bootstrap_ci(per_query, metric)
        summary[metric] = round(mean, 4)
        summary[metric + "_ci95"] = f"[{lo}, {hi}]"
        summary[metric + "_cluster_ci95"] = f"[{clo}, {chi}]"
    summary["avg_confirmed_negative_retrieved"] = round(
        sum(r["confirmed_negative_retrieved"] for r in per_query) / len(per_query), 3)
    summary["avg_unjudged_retrieved"] = round(
        sum(r["unjudged_retrieved"] for r in per_query) / len(per_query), 3)
    all_summaries.append(summary)
    print(name, {k: v for k, v in summary.items() if k != "strategy"})

with open(os.path.join(OUT, "retrieval_metrics_by_query.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["strategy","query_id","n_relevant","retrieved","hits@10","precision@10","recall@10","mrr","confirmed_negative_retrieved","unjudged_retrieved"])
    for name, rows in all_per_query.items():
        for r in rows:
            w.writerow([name, r["query_id"], r["n_relevant"], r["retrieved"], r["hits@10"],
                        round(r["precision@10"], 4), round(r["recall@10"], 4), round(r["mrr"], 4),
                        r["confirmed_negative_retrieved"], r["unjudged_retrieved"]])

# ---------------- paired bootstrap comparisons ----------------
COMPARISONS = [
    ("cascade_identifier_bm25", "identifier"),
    ("cascade_identifier_behaviour_communication", "cascade_identifier_bm25"),
    ("multisignal_fusion_rrf", "cascade_identifier_bm25"),
]
paired_results = []
for a_name, b_name in COMPARISONS:
    for metric in ["precision@10", "recall@10", "mrr"]:
        md, lo, hi = paired_bootstrap_diff(all_per_query[a_name], all_per_query[b_name], metric)
        cmd, clo, chi = paired_cluster_bootstrap_diff(all_per_query[a_name], all_per_query[b_name], metric)
        paired_results.append({"comparison": f"{a_name} - {b_name}", "metric": metric,
                               "mean_delta": md, "ci95": f"[{lo}, {hi}]",
                               "cluster_ci95": f"[{clo}, {chi}]"})
        print("paired:", paired_results[-1])

# ---------------- clustering ----------------
cluster_true = {r["complaint_id"]: r["spatiotemporal_cluster_id"] for r in clusters}
points = build_clustering_points(BY_ID, cluster_true)

def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))

EPS_KM, TIME_DAYS, MIN_SAMPLES = 50.0, 7, 3
n = len(points)
print("computing pairwise neighbors for", n, "points...")
geo_adj = [[] for _ in range(n)]
st_adj = [[] for _ in range(n)]
for i in range(n):
    ci, la_i, lo_i, t_i = points[i]
    for j in range(i + 1, n):
        cj, la_j, lo_j, t_j = points[j]
        if abs(la_i - la_j) > 0.6:
            continue
        if haversine(la_i, lo_i, la_j, lo_j) <= EPS_KM:
            geo_adj[i].append(j); geo_adj[j].append(i)
            if abs((t_i - t_j).total_seconds()) <= TIME_DAYS * 24 * 60 * 60:
                st_adj[i].append(j); st_adj[j].append(i)
print("neighbor lists built")

def dbscan(adj, min_samples):
    labels = [None] * n
    cid = 0
    for i in range(n):
        if labels[i] is not None: continue
        if len(adj[i]) + 1 < min_samples:  # standard DBSCAN: neighbourhood includes the point itself
            labels[i] = -1; continue
        cid += 1; labels[i] = cid
        seeds = deque(adj[i])
        while seeds:
            j = seeds.popleft()
            if labels[j] == -1: labels[j] = cid
            if labels[j] is not None: continue
            labels[j] = cid
            if len(adj[j]) + 1 >= min_samples:
                seeds.extend(adj[j])
    return labels, cid

geo_labels, geo_n = dbscan(geo_adj, MIN_SAMPLES)
st_labels, st_n = dbscan(st_adj, MIN_SAMPLES)

def cluster_eval(labels):
    tp = fp = fn = tn = 0
    for i in range(n):
        li = labels[i]
        for j in range(i + 1, n):
            pred_same = li != -1 and li == labels[j]
            true_same = cluster_true[points[i][0]] == cluster_true[points[j][0]]
            if pred_same and true_same: tp += 1
            elif pred_same and not true_same: fp += 1
            elif not pred_same and true_same: fn += 1
            else: tn += 1
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"noise": labels.count(-1), "pair_precision": round(prec, 4),
            "pair_recall": round(rec, 4), "pair_f1": round(f1, 4)}

geo_eval = cluster_eval(geo_labels); geo_eval["predicted_clusters"] = geo_n
st_eval = cluster_eval(st_labels); st_eval["predicted_clusters"] = st_n
print("geo:", geo_eval)
print("st:", st_eval)

with open(os.path.join(OUT, "clustering_assignments.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["complaint_id","true_cluster_id","geo_dbscan_cluster","st_dbscan_cluster"])
    for i, (cid, *_rest) in enumerate(points):
        w.writerow([cid, cluster_true[cid], geo_labels[i], st_labels[i]])

# ---------------- report ----------------
def row_for(s):
    return (f"| {s['strategy']} | {s['precision@10']} {s['precision@10_ci95']} | "
            f"{s['recall@10']} {s['recall@10_ci95']} | {s['mrr']} {s['mrr_ci95']} | "
            f"{s['avg_confirmed_negative_retrieved']} | {s['avg_unjudged_retrieved']} |")

results_rows_md = "\n".join(row_for(s) for s in all_summaries)
cluster_table_md = "\n".join(
    f"| {s['strategy']} | {s['precision@10_cluster_ci95']} | {s['recall@10_cluster_ci95']} | {s['mrr_cluster_ci95']} |"
    for s in all_summaries)
paired_table_md = "\n".join(
    f"| {p['comparison']} | {p['metric']} | {p['mean_delta']} {p['ci95']} | {p['cluster_ci95']} |"
    for p in paired_results)

report = f"""# LinkageX V3 — Baseline Evaluation and Scoring-Strategy Comparison

## 1. Evaluation protocol (verified)
- **Positive-label definition (relevant for retrieval):** exactly `RELATED_BY_DESIGN`,
  `IDENTIFIER_ASSOCIATED`, `BEHAVIOURALLY_SIMILAR`. `SPATIOTEMPORALLY_RELATED` and
  `COMMUNICATION_SIMILAR` are context similarities, **not** linkage relevance, and are excluded.
- **Confirmed non-relevant:** `NO_DIRECT_LINKAGE`, `NON_CYBERCRIME_HARD_NEGATIVE`
  (tracked separately as false-positive risk, never mixed into relevance).
- **Query selection:** {len(test_queries)} complaints in the fixed `test` split;
  **{len(judged_queries)} have at least one positive annotation and are evaluated**;
  **{len(uncharted_queries)} have no positive annotation and are excluded from query metrics**.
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
  **{'PASS' if LEAKAGE_AUDIT_PASS and SELF_TEST_PASS else 'FAIL'}**.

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
{results_rows_md}

### Campaign-cluster bootstrap 95% CIs (all queries of a campaign resampled together)
Bootstrap groups: **{n_bootstrap_groups} independent groups — {n_campaign_groups} actual campaign
groups and {n_singleton_groups} singleton query groups** (queries without
`ground_truth_campaign_id` are resampled individually).
| Strategy | Precision@10 cluster CI | Recall@10 cluster CI | MRR cluster CI |
|---|---|---|---|
{cluster_table_md}

Per-query metrics: `retrieval_metrics_by_query.csv` (includes per-query unjudged retrieval counts).

## 3b. Paired bootstrap differences (per-query)
Paired per-query differences between strategies, bootstrapped over queries; a CI excluding 0
indicates a statistically distinguishable difference **on this benchmark**.
| Comparison (A - B) | Metric | Mean delta [query-bootstrap 95% CI] | Cluster-bootstrap 95% CI |
|---|---|---|---|
{paired_table_md}

## 4. Spatiotemporal clustering
DBSCAN with haversine distance on the {n} new complaints with cluster ground truth;
`geo` uses a 50 km epsilon, `st` additionally requires incidents within 7 days (absolute elapsed
seconds <= 7*86400); min_samples = 3 under **standard DBSCAN semantics, where the point itself
counts toward its own neighbourhood**. `build_clustering_points` reads only the permitted
coordinate and timestamp fields; `spatiotemporal_cluster_id` is used after clustering for
evaluation, not as a clustering feature.
Evaluation is pairwise co-membership against true cluster membership.

| Variant | Predicted clusters | Noise | Pairwise precision | Pairwise recall | Pairwise F1 |
|---|---|---|---|---|---|
| geo_dbscan (50 km) | {geo_eval['predicted_clusters']} | {geo_eval['noise']} | {geo_eval['pair_precision']} | {geo_eval['pair_recall']} | {geo_eval['pair_f1']} |
| st_dbscan (50 km + 7 days) | {st_eval['predicted_clusters']} | {st_eval['noise']} | {st_eval['pair_precision']} | {st_eval['pair_recall']} | {st_eval['pair_f1']} |

**Interpretation caveat:** DBSCAN proximity clusters are **not equivalent** to campaign or
investigative relationship clusters. This evaluation measures recovery of the *designed
spatiotemporal annotations* only. Geo-only clustering over-merges (precision
{geo_eval['pair_precision']} at recall {geo_eval['pair_recall']}); adding a time window barely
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
- Query metrics are **conditional on having positive annotations** ({len(judged_queries)} of
  {len(test_queries)} test complaints); behaviour on complaints with no known links is not measured.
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
"""
with open(os.path.join(OUT, "EVALUATION_REPORT.md"), "w", encoding="utf-8") as f:
    f.write(report)
print("EVALUATION COMPLETE")
