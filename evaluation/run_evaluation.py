#!/usr/bin/env python3
"""LinkageX V3 baseline evaluation.

Strategies are evaluated SEPARATELY (no learned or hand-chosen score fusion):
  - identifier : exact attacker-identifier overlap
  - bm25       : BM25 over complaint_text
  - behaviour  : behavioural_tags overlap + modus operandi token overlap
  - cascade    : identifier matches first, then BM25 to fill top-10

Ground-truth columns (campaign ids, attack_pattern_id, cluster ids, pairwise
labels) are NEVER used as retrieval/clustering features; they are used only
to score results. Unannotated pairs are UNJUDGED and excluded from metrics.
"""
import csv, json, math, os, random
from collections import defaultdict, Counter, deque
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.dirname(os.path.abspath(__file__))
random.seed(42)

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

ATTACKER_FIELDS = ["attacker_phone_numbers","attacker_email_addresses","attacker_upi_ids","attacker_urls",
                   "attacker_domains","attacker_social_media_handles","attacker_bank_accounts","attacker_ifsc_codes",
                   "attacker_ip_addresses","attacker_crypto_wallets","other_attacker_identifiers"]

# ---------- identifier index ----------
value_to_docs = defaultdict(set)
doc_values = {}
for cid, r in BY_ID.items():
    vals = set()
    for f in ATTACKER_FIELDS:
        vals.update(J(r[f]))
    doc_values[cid] = vals
    for v in vals:
        value_to_docs[v].add(cid)

# ---------- BM25 ----------
def tokenize(text):
    return [t for t in re_split(text.lower()) if len(t) > 2]

def re_split(text):
    return __import__("re").findall(r"[a-z0-9]+", text)

doc_tokens = {cid: tokenize(r["complaint_text"] or "") for cid, r in BY_ID.items()}
doc_len = {cid: len(t) for cid, t in doc_tokens.items()}
avg_len = sum(doc_len.values()) / len(doc_len)
df = Counter()
tf = {}
for cid, toks in doc_tokens.items():
    c = Counter(toks)
    tf[cid] = c
    for t in c:
        df[t] += 1
N = len(BY_ID)
K1, B = 1.5, 0.75
idf = {t: math.log(1 + (N - d + 0.5) / (d + 0.5)) for t, d in df.items()}
postings = defaultdict(list)
for cid, c in tf.items():
    for t, f in c.items():
        postings[t].append((cid, f))

def bm25_score(qid, cid):
    qtoks = doc_tokens[qid]
    qtf = Counter(qtoks)
    score = 0.0
    dlen = doc_len[cid]
    for t, qf in qtf.items():
        if t not in idf: continue
        f = tf[cid].get(t, 0)
        if f == 0: continue
        score += idf[t] * (f * (K1 + 1)) / (f + K1 * (1 - B + B * dlen / avg_len)) * qf
    return score

def bm25_rank(qid, candidates, k=10):
    # score only docs sharing at least one query token
    scores = defaultdict(float)
    for t in set(doc_tokens[qid]):
        if t not in idf: continue
        for cid, f in postings[t]:
            if cid == qid or cid not in candidates: continue
            dlen = doc_len[cid]
            scores[cid] += idf[t] * (f * (K1 + 1)) / (f + K1 * (1 - B + B * dlen / avg_len))
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    return [cid for cid, _ in ranked[:k]]

# ---------- behaviour features ----------
behaviour_feats = {}
for cid, r in BY_ID.items():
    tags = set(J(r["behavioural_tags"]))
    modus_tokens = set(re_split((r["modus_operandi"] or "").lower()))
    behaviour_feats[cid] = (tags, modus_tokens)

def behaviour_score(a, b):
    ta, ma = behaviour_feats[a]
    tb, mb = behaviour_feats[b]
    tag_overlap = len(ta & tb)
    jaccard = len(ma & mb) / len(ma | mb) if (ma or mb) else 0.0
    return tag_overlap + jaccard

# ---------- relevance judgments ----------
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

# ---------- retrieval strategies ----------
def identifier_rank(qid, k=10):
    qvals = doc_values[qid]
    cand = defaultdict(int)
    for v in qvals:
        for cid in value_to_docs[v]:
            if cid != qid:
                cand[cid] += 1
    ranked = sorted(cand.items(), key=lambda kv: (-kv[1], kv[0]))
    return [cid for cid, _ in ranked[:k]], set(cand)

def behaviour_rank(qid, k=10):
    scores = []
    for cid in IDS:
        if cid == qid: continue
        s = behaviour_score(qid, cid)
        if s > 0:
            scores.append((cid, s))
    scores.sort(key=lambda kv: (-kv[1], kv[0]))
    return [cid for cid, _ in scores[:k]]

def evaluate_strategy(name, rank_fn):
    queries = [cid for cid in IDS if split_of.get(cid) == "test"]
    per_query = []
    agg = defaultdict(list)
    for qid in queries:
        R = relevant.get(qid, set())
        retrieved = rank_fn(qid)
        hits = [c for c in retrieved if c in R]
        neg_hits = [c for c in retrieved if c in confirmed_neg.get(qid, set())]
        if not R:
            continue  # unjudged query: no positive annotation
        prec = len(hits) / len(retrieved) if retrieved else 0.0
        rec = len(hits) / len(R)
        mrr = 0.0
        for i, c in enumerate(retrieved):
            if c in R:
                mrr = 1.0 / (i + 1); break
        per_query.append({"query_id": qid, "n_relevant": len(R), "retrieved": len(retrieved),
                          "hits@10": len(hits), "precision@10": round(prec, 4), "recall@10": round(rec, 4),
                          "mrr": round(mrr, 4), "confirmed_negative_retrieved": len(neg_hits)})
        agg["prec"].append(prec); agg["rec"].append(rec); agg["mrr"].append(mrr)
        agg["neg"].append(len(neg_hits)); agg["hits"].append(len(hits))
    n = len(per_query)
    summary = {
        "strategy": name,
        "queries_with_relevance": n,
        "precision@10": round(sum(agg["prec"]) / n, 4) if n else 0,
        "recall@10": round(sum(agg["rec"]) / n, 4) if n else 0,
        "mrr": round(sum(agg["mrr"]) / n, 4) if n else 0,
        "avg_hits@10": round(sum(agg["hits"]) / n, 3) if n else 0,
        "avg_confirmed_negative_retrieved": round(sum(agg["neg"]) / n, 3) if n else 0,
    }
    return summary, per_query

def cascade_rank(qid, k=10):
    id_rank, id_cands = identifier_rank(qid, k=k)
    result = list(id_rank)
    if len(result) < k:
        remaining = set(IDS) - set(result) - {qid}
        for cid in bm25_rank(qid, remaining, k=k - len(result)):
            result.append(cid)
            if len(result) >= k: break
    return result

strategies = {
    "identifier": lambda q: identifier_rank(q)[0],
    "bm25": lambda q: bm25_rank(q, set(IDS)),
    "behaviour": behaviour_rank,
    "cascade_identifier_then_bm25": cascade_rank,
}

all_summaries = []
all_per_query = {}
for name, fn in strategies.items():
    summary, per_query = evaluate_strategy(name, fn)
    all_summaries.append(summary)
    all_per_query[name] = per_query
    print(name, summary)

with open(os.path.join(OUT, "retrieval_metrics_by_query.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["strategy","query_id","n_relevant","retrieved","hits@10","precision@10","recall@10","mrr","confirmed_negative_retrieved"])
    for name, rows in all_per_query.items():
        for r in rows:
            w.writerow([name, r["query_id"], r["n_relevant"], r["retrieved"], r["hits@10"],
                        r["precision@10"], r["recall@10"], r["mrr"], r["confirmed_negative_retrieved"]])

# ---------- clustering ----------
cluster_true = {r["complaint_id"]: r["spatiotemporal_cluster_id"] for r in clusters}
cluster_ids = sorted(cluster_true)
points = []
for cid in cluster_ids:
    r = BY_ID[cid]
    points.append((cid, float(r["incident_latitude"]), float(r["incident_longitude"]),
                   datetime.fromisoformat(r["incident_start_timestamp"])))

def haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))

EPS_KM = 50.0
TIME_DAYS = 7
MIN_SAMPLES = 3
n = len(points)
print("computing pairwise neighbors for", n, "points...")
geo_adj = [[] for _ in range(n)]
st_adj = [[] for _ in range(n)]
for i in range(n):
    ci, la_i, lo_i, t_i = points[i]
    for j in range(i + 1, n):
        cj, la_j, lo_j, t_j = points[j]
        if abs(la_i - la_j) > 0.6:  # cheap prefilter (~66 km)
            continue
        d = haversine(la_i, lo_i, la_j, lo_j)
        if d <= EPS_KM:
            geo_adj[i].append(j); geo_adj[j].append(i)
            if abs((t_i - t_j).days) <= TIME_DAYS:
                st_adj[i].append(j); st_adj[j].append(i)
print("neighbor lists built")

def dbscan(adj, min_samples):
    labels = [None] * n
    cid = 0
    for i in range(n):
        if labels[i] is not None: continue
        if len(adj[i]) < min_samples:
            labels[i] = -1; continue
        cid += 1; labels[i] = cid
        seeds = deque(adj[i])
        while seeds:
            j = seeds.popleft()
            if labels[j] == -1:
                labels[j] = cid
            if labels[j] is not None: continue
            labels[j] = cid
            if len(adj[j]) >= min_samples:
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
    return {"predicted_clusters": None, "noise": labels.count(-1), "pair_precision": round(prec, 4),
            "pair_recall": round(rec, 4), "pair_f1": round(f1, 4), "tp": tp, "fp": fp, "fn": fn}

geo_eval = cluster_eval(geo_labels); geo_eval["predicted_clusters"] = geo_n
st_eval = cluster_eval(st_labels); st_eval["predicted_clusters"] = st_n
print("geo:", geo_eval)
print("st:", st_eval)

with open(os.path.join(OUT, "clustering_assignments.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["complaint_id","true_cluster_id","geo_dbscan_cluster","st_dbscan_cluster"])
    for i, (cid, *_rest) in enumerate(points):
        w.writerow([cid, cluster_true[cid], geo_labels[i], st_labels[i]])

# ---------- report ----------
test_queries = [cid for cid in IDS if split_of.get(cid) == "test"]
queries_with_rel = sum(1 for q in test_queries if relevant.get(q))
report = f"""# LinkageX V3 — Baseline Evaluation Report

## Protocol
- **Queries:** the {len(test_queries)} complaints in the `test` split; {queries_with_rel} have at least one positive pairwise annotation.
- **Relevant items:** partners labelled RELATED_BY_DESIGN, IDENTIFIER_ASSOCIATED or BEHAVIOURALLY_SIMILAR.
- **Confirmed non-relevant:** partners labelled NO_DIRECT_LINKAGE or NON_CYBERCRIME_HARD_NEGATIVE (tracked separately as false-positive risk).
- **Unjudged pairs are excluded** from metrics, not treated as negatives.
- **Candidate pool:** all other complaints in the corpus (full-corpus retrieval, per the V2 methodology).
- **No ground-truth column is used as a feature.** Campaign ids, attack_pattern_id, cluster ids and pairwise labels are used only for scoring.
- **No numerical weights or score fusion were chosen.** Each evidence dimension is evaluated separately, plus one deterministic cascade (identifier matches first, then BM25) as a strategy comparison.

## Retrieval baselines (test split)
| Strategy | Queries with relevance | Precision@10 | Recall@10 | MRR | Avg hits@10 | Avg confirmed-negative retrieved |
|---|---|---|---|---|---|---|
""" + "\n".join(
    f"| {s['strategy']} | {s['queries_with_relevance']} | {s['precision@10']} | {s['recall@10']} | {s['mrr']} | {s['avg_hits@10']} | {s['avg_confirmed_negative_retrieved']} |"
    for s in all_summaries) + f"""

Per-query metrics: `retrieval_metrics_by_query.csv`.

## Spatiotemporal clustering (3,980 new complaints with cluster ground truth)
DBSCAN with haversine distance; `geo` uses a 50 km epsilon, `st` additionally requires incidents within 7 days; min_samples = 3.
Evaluation is pairwise co-membership against true cluster membership (noise predictions count as non-members).

| Variant | Predicted clusters | Noise points | Pairwise precision | Pairwise recall | Pairwise F1 |
|---|---|---|---|---|---|
| geo_dbscan (50 km) | {geo_eval['predicted_clusters']} | {geo_eval['noise']} | {geo_eval['pair_precision']} | {geo_eval['pair_recall']} | {geo_eval['pair_f1']} |
| st_dbscan (50 km + 7 days) | {st_eval['predicted_clusters']} | {st_eval['noise']} | {st_eval['pair_precision']} | {st_eval['pair_recall']} | {st_eval['pair_f1']} |

True clusters: {len(set(cluster_true.values()))}. Assignments: `clustering_assignments.csv`.

## Notes and limitations
- These are **unsupervised baselines**, not tuned models; no weights were fitted.
- Retrieval relevance covers only the three linkage labels; SPATIOTEMPORALLY_RELATED and
  COMMUNICATION_SIMILAR pairs are context similarities, not linkage relevance, and were excluded.
- Cluster ground truth covers new complaints only; original 1,020 rows are outside this evaluation.
- Next step per the agreed methodology: compare alternative scoring strategies experimentally
  (e.g. identifier-first cascades vs learned fusion) once provenance is frozen.
"""
with open(os.path.join(OUT, "EVALUATION_REPORT.md"), "w", encoding="utf-8") as f:
    f.write(report)
print("EVALUATION COMPLETE")
