"""Reusable exploratory LinkageX V3 analyses for Google Colab and local Python.

All feature functions use complaint-level features only. Ground-truth files are
loaded separately for optional evaluation and are never used as model features.
Clustering operates on all eligible master complaints; ground-truth cluster IDs
are joined only in a separate evaluation step.

The exploratory identifier policy uses raw values from every ATTACKER_FIELDS
column. It differs from the frozen pairwise annotation derivation rules, which
use a restricted identifier set and special URL/domain handling. It is not
annotation-aligned and must not be used for benchmark comparisons without a
separate evaluation protocol.
"""
from __future__ import annotations

import ast
import json
import math
import re
from collections import Counter, defaultdict, deque
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer


FILE_NAMES = {
    "master": "LINKAGEX_MASTER_CASES_V3.csv",
    "pairwise": "LINKAGEX_PAIRWISE_GROUND_TRUTH_V3.csv",
    "clusters": "LINKAGEX_SPATIOTEMPORAL_CLUSTERS_V3.csv",
    "splits": "LINKAGEX_SPLITS_V3.csv",
    "campaign": "LINKAGEX_CAMPAIGN_GROUND_TRUTH_V3.csv",
    "attack_patterns": "LINKAGEX_ATTACK_PATTERN_GROUND_TRUTH_V3.csv",
}
ATTACKER_FIELDS = (
    "attacker_phone_numbers",
    "attacker_email_addresses",
    "attacker_upi_ids",
    "attacker_urls",
    "attacker_domains",
    "attacker_social_media_handles",
    "attacker_bank_accounts",
    "attacker_ifsc_codes",
    "attacker_ip_addresses",
    "attacker_crypto_wallets",
    "other_attacker_identifiers",
)
VIEWER_INPUT_COLUMNS = (
    "complaint_id",
    "complaint_text",
    "behavioural_tags",
    "modus_operandi",
    "deception_method",
    *ATTACKER_FIELDS,
    "communication_channel",
    "primary_communication_channel",
    "communication_sequence",
    "incident_start_timestamp",
    "incident_time_of_day",
    "incident_latitude",
    "incident_longitude",
    "incident_city",
    "incident_district",
    "incident_state",
)
VICTIM_GROUP_COLUMNS = {
    "victim_age_group",
    "victim_gender",
    "victim_profession",
    "victim_profession_detail",
    "victim_entity_type",
    "victim_organization_type",
    "victim_organization_sector",
    "victim_city",
    "victim_district",
    "victim_state",
}


def load_v3_data(data_dir):
    """Load available V3 CSV files from a Colab or local directory."""
    data_dir = Path(data_dir)
    frames = {}
    for key, filename in FILE_NAMES.items():
        path = data_dir / filename
        if path.is_file():
            frames[key] = pd.read_csv(path, dtype=str, keep_default_na=False)
    if "master" not in frames:
        raise FileNotFoundError(f"Missing {FILE_NAMES['master']} in {data_dir}")
    return frames


def select_viewer_input_columns(master):
    """Select only fields permitted for the complaint-ID explanation viewer."""
    columns = [column for column in VIEWER_INPUT_COLUMNS if column in master.columns]
    return master.loc[:, columns].copy()


def parse_list(value):
    """Parse JSON or Python-list values while preserving empty values as lists."""
    if value is None:
        return []
    if not isinstance(value, (list, tuple, set)) and pd.isna(value):
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none"}:
        return []
    parsed = None
    for parser in (json.loads, ast.literal_eval):
        try:
            parsed = parser(text)
            break
        except (ValueError, SyntaxError, TypeError):
            continue
    if parsed is None:
        return [text]
    if isinstance(parsed, (list, tuple, set)):
        return [str(item).strip() for item in parsed if str(item).strip()]
    result = str(parsed).strip()
    return [result] if result else []


def parse_sequence(value):
    """Parse either a JSON list or an ordered arrow-separated sequence."""
    if isinstance(value, str) and "->" in value:
        return [part.strip() for part in value.split("->") if part.strip()]
    return parse_list(value)


def tokenize(text):
    """Tokenize text for the deterministic BM25 index."""
    return [token for token in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(token) > 2]


def _require_columns(frame, columns, name):
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ValueError(f"{name} is missing required columns: {missing}")


def _present(value):
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return bool(text) and text.lower() not in {"nan", "none"}


def _is_classified_cybercrime(value):
    if not _present(value):
        return False
    normalized = str(value).strip().upper().replace("-", "_").replace(" ", "_")
    return normalized not in {
        "NOT_CLASSIFIED",
        "NON_CYBERCRIME",
        "NON_CYBERCRIME_HARD_NEGATIVE",
        "UNKNOWN",
        "NOT_APPLICABLE",
        "NOT_REPORTED",
    }


class BM25Index:
    """Deterministic BM25 index over complaint narratives."""

    def __init__(self, complaint_ids, texts, k1=1.5, b=0.75):
        self.ids = list(complaint_ids)
        self.position = {cid: i for i, cid in enumerate(self.ids)}
        self.k1 = k1
        self.b = b
        self.tokens = [tokenize(text) for text in texts]
        self.term_freq = [Counter(tokens) for tokens in self.tokens]
        self.doc_len = [len(tokens) for tokens in self.tokens]
        self.avg_len = sum(self.doc_len) / len(self.doc_len) if self.doc_len else 0.0
        if not self.avg_len:
            raise ValueError("BM25 requires at least one non-empty complaint narrative")
        self.doc_freq = Counter()
        self.postings = defaultdict(list)
        for cid, frequencies in zip(self.ids, self.term_freq):
            for term, frequency in frequencies.items():
                self.doc_freq[term] += 1
                self.postings[term].append((cid, frequency))
        n_docs = len(self.ids)
        self.idf = {
            term: math.log(1 + (n_docs - frequency + 0.5) / (frequency + 0.5))
            for term, frequency in self.doc_freq.items()
        }

    def scores(self, query_id):
        """Return BM25 scores for all non-query documents with term overlap."""
        query_index = self.position[query_id]
        scores = defaultdict(float)
        for term in set(self.tokens[query_index]):
            if term not in self.idf:
                continue
            for cid, frequency in self.postings[term]:
                if cid == query_id:
                    continue
                denominator = frequency + self.k1 * (
                    1 - self.b + self.b * self.doc_len[self.position[cid]] / self.avg_len
                )
                scores[cid] += self.idf[term] * (frequency * (self.k1 + 1)) / denominator
        return dict(scores)


class HybridRetriever:
    """Experimental full-corpus hybrid retrieval over four evidence rankings.

    The default semantic signal is TF-IDF similarity, a lightweight lexical
    semantic proxy. Pass a sentence-transformers model name to use embeddings.
    Reciprocal rank fusion and the optional identifier-first cascade are
    exploratory alternatives, not a selected final score-fusion strategy or a
    benchmark evaluation. The full corpus is transductive and ignores splits.
    """

    def __init__(self, master, semantic_model=None):
        _require_columns(
            master,
            ["complaint_id", "complaint_text", "behavioural_tags", "modus_operandi", "deception_method"]
            + list(ATTACKER_FIELDS),
            "master",
        )
        if master.empty:
            raise ValueError("master must contain at least one complaint")
        self.master = master.reset_index(drop=True).copy()
        self.ids = self.master["complaint_id"].tolist()
        self.position = {cid: i for i, cid in enumerate(self.ids)}
        self.texts = self.master["complaint_text"].fillna("").tolist()
        self.semantic_model = semantic_model
        self.bm25 = BM25Index(self.ids, self.texts)
        self._build_identifier_index()
        self._build_behaviour_index()
        self._build_semantic_index()

    def _build_identifier_index(self):
        self.identifier_values = {cid: set() for cid in self.ids}
        self.identifier_fields = {cid: defaultdict(set) for cid in self.ids}
        self.value_to_ids = defaultdict(set)
        for _, row in self.master.iterrows():
            cid = row["complaint_id"]
            for field in ATTACKER_FIELDS:
                for value in parse_list(row.get(field, "")):
                    if not value:
                        continue
                    self.identifier_values[cid].add(value)
                    self.identifier_fields[cid][value].add(field)
                    self.value_to_ids[value].add(cid)

    def _build_behaviour_index(self):
        self.behaviour_tags = {}
        self.modus_tokens = {}
        self.deception_methods = {}
        for _, row in self.master.iterrows():
            cid = row["complaint_id"]
            self.behaviour_tags[cid] = set(parse_list(row.get("behavioural_tags", "")))
            self.modus_tokens[cid] = set(tokenize(row.get("modus_operandi", "")))
            self.deception_methods[cid] = row.get("deception_method", "")

    def _build_semantic_index(self):
        if self.semantic_model is None:
            self.vectorizer = TfidfVectorizer(
                lowercase=True,
                ngram_range=(1, 2),
                min_df=1,
                max_features=50000,
            )
            self.semantic_matrix = self.vectorizer.fit_transform(self.texts)
            self.semantic_kind = "tfidf"
            return
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise ImportError(
                "Install sentence-transformers to use semantic_model, or use the default TF-IDF backend."
            ) from exc
        model = SentenceTransformer(self.semantic_model)
        embeddings = np.asarray(model.encode(self.texts, show_progress_bar=False), dtype=float)
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        self.semantic_matrix = embeddings / np.where(norms == 0, 1.0, norms)
        self.semantic_kind = self.semantic_model

    def identifier_scores(self, query_id):
        """Score candidates by shared attacker-associated identifier values."""
        candidates = Counter()
        for value in self.identifier_values[query_id]:
            for cid in self.value_to_ids[value]:
                if cid != query_id:
                    candidates[cid] += 1
        return dict(candidates)

    def bm25_scores(self, query_id):
        return self.bm25.scores(query_id)

    def semantic_scores(self, query_id):
        """Return semantic scores while preserving dense negative similarities.

        Sparse TF-IDF retains positive-overlap candidates. Dense sentence
        embeddings retain every non-query candidate, including negative and zero
        cosine similarities, so their ranking is not silently truncated.
        """
        query_index = self.position[query_id]
        if hasattr(self.semantic_matrix, "tocsr"):
            similarities = self.semantic_matrix[query_index].dot(self.semantic_matrix.T).toarray().ravel()
            similarities[query_index] = 0.0
            return {
                cid: float(similarities[index])
                for index, cid in enumerate(self.ids)
                if index != query_index and similarities[index] > 0
            }
        similarities = np.asarray(
            self.semantic_matrix @ self.semantic_matrix[query_index]
        ).ravel()
        return {
            cid: float(similarities[index])
            for index, cid in enumerate(self.ids)
            if index != query_index
        }

    def behaviour_scores(self, query_id):
        """Return an exploratory, uncalibrated behavioural heuristic score.

        The score is tag overlap + modus-operandi Jaccard similarity + exact deception-method match.
        It is not a selected final weighting strategy or a benchmark-evaluated score.
        """
        query_tags = self.behaviour_tags[query_id]
        query_modus = self.modus_tokens[query_id]
        query_deception = self.deception_methods[query_id]
        scores = {}
        for cid in self.ids:
            if cid == query_id:
                continue
            tag_overlap = len(query_tags & self.behaviour_tags[cid])
            modus_union = query_modus | self.modus_tokens[cid]
            modus_similarity = (
                len(query_modus & self.modus_tokens[cid]) / len(modus_union) if modus_union else 0.0
            )
            deception_match = float(
                bool(query_deception) and query_deception == self.deception_methods[cid]
            )
            score = tag_overlap + modus_similarity + deception_match
            if score > 0:
                scores[cid] = score
        return scores

    def signal_rankings(self, query_id):
        """Return raw scores and deterministic rankings for each evidence signal."""
        raw_scores = {
            "identifier": self.identifier_scores(query_id),
            "bm25": self.bm25_scores(query_id),
            "semantic": self.semantic_scores(query_id),
            "behaviour": self.behaviour_scores(query_id),
        }
        rankings = {
            signal: [
                cid
                for cid, _ in sorted(scores.items(), key=lambda item: (-item[1], item[0]))
            ]
            for signal, scores in raw_scores.items()
        }
        return rankings, raw_scores

    def _hybrid_frame(self, query_id, rankings, raw_scores, k, rrf_k, identifier_first=False):
        rrf_scores = defaultdict(float)
        rank_maps = {}
        for signal, ranking in rankings.items():
            rank_maps[signal] = {cid: rank for rank, cid in enumerate(ranking, start=1)}
            for rank, cid in enumerate(ranking, start=1):
                rrf_scores[cid] += 1.0 / (rrf_k + rank)
        ranked_rrf = sorted(rrf_scores.items(), key=lambda item: (-item[1], item[0]))
        if identifier_first:
            identifier_candidates = rankings["identifier"][:k]
            identifier_set = set(identifier_candidates)
            selected = identifier_candidates + [
                cid for cid, _ in ranked_rrf if cid not in identifier_set
            ]
            ordered = [(cid, rrf_scores[cid]) for cid in selected[:k]]
            selection_reasons = {cid: "identifier_match" for cid in identifier_candidates}
        else:
            ordered = ranked_rrf[:k]
            selection_reasons = {}
        rows = []
        for cid, hybrid_score in ordered:
            row = {
                "query_id": query_id,
                "candidate_id": cid,
                "hybrid_rrf": hybrid_score,
                "selection_reason": selection_reasons.get(cid, "rrf_fill"),
                "shared_identifiers": sorted(
                    self.identifier_values[query_id] & self.identifier_values[cid]
                ),
            }
            for signal in rankings:
                row[f"{signal}_rank"] = rank_maps[signal].get(cid)
                row[f"{signal}_score"] = raw_scores[signal].get(cid, 0.0)
            rows.append(row)
        return pd.DataFrame(rows)

    def hybrid_rank(self, query_id, k=10, rrf_k=60, identifier_first=False):
        """Return exploratory full-corpus results for an experimental fusion alternative."""
        rankings, raw_scores = self.signal_rankings(query_id)
        return self._hybrid_frame(query_id, rankings, raw_scores, k, rrf_k, identifier_first)

    def explain_query(self, query_id, k=10, rrf_k=60, identifier_first=False):
        """Return exploratory hybrid results and separate signal rankings, not benchmark metrics."""
        rankings, raw_scores = self.signal_rankings(query_id)
        hybrid = self._hybrid_frame(query_id, rankings, raw_scores, k, rrf_k, identifier_first)
        tables = {}
        for signal, ranking in rankings.items():
            tables[signal] = pd.DataFrame(
                [
                    {"rank": rank, "candidate_id": cid, "score": raw_scores[signal][cid]}
                    for rank, cid in enumerate(ranking[:k], start=1)
                ]
            )
        return hybrid, tables

    def shared_identifier_evidence(self, query_id, candidate_id):
        """Return shared values with field provenance for each complaint separately."""
        shared = self.identifier_values[query_id] & self.identifier_values[candidate_id]
        return [
            {
                "identifier": value,
                "query_fields": sorted(self.identifier_fields[query_id][value]),
                "candidate_fields": sorted(self.identifier_fields[candidate_id][value]),
            }
            for value in sorted(shared)
        ]

    def cascade_identifier_bm25(self, query_id, k=10):
        """Replay the frozen identifier→BM25 cascade using complaint fields only."""
        if k < 0:
            raise ValueError("k must be non-negative")
        if query_id not in self.position:
            raise ValueError(f"Unknown query_id: {query_id}")
        identifier_ranking = [
            cid
            for cid, _ in sorted(
                self.identifier_scores(query_id).items(),
                key=lambda item: (-item[1], item[0]),
            )
        ]
        selected = identifier_ranking[:k]
        if len(selected) < k:
            selected_set = set(selected)
            bm25_ranking = [
                cid
                for cid, _ in sorted(
                    self.bm25_scores(query_id).items(),
                    key=lambda item: (-item[1], item[0]),
                )
            ]
            selected.extend(cid for cid in bm25_ranking if cid not in selected_set)
        return selected[:k]

    def cascade_rank(self, query_id, k=10):
        """Return candidate IDs in frozen-cascade order."""
        return self.cascade_identifier_bm25(query_id, k=k)

    @staticmethod
    def _finite_number(value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return None
        return number if math.isfinite(number) else None

    def _cascade_context(self, query_id, candidate_id):
        query_row = self.master.iloc[self.position[query_id]]
        candidate_row = self.master.iloc[self.position[candidate_id]]
        context = {}

        query_tags = self.behaviour_tags[query_id]
        candidate_tags = self.behaviour_tags[candidate_id]
        query_modus = self.modus_tokens[query_id]
        candidate_modus = self.modus_tokens[candidate_id]
        query_deception = self.deception_methods[query_id]
        candidate_deception = self.deception_methods[candidate_id]
        behaviour = {}
        if query_tags or candidate_tags:
            behaviour["shared_tags"] = sorted(query_tags & candidate_tags)
            behaviour["tag_overlap"] = len(query_tags & candidate_tags)
        if query_modus or candidate_modus:
            modus_union = query_modus | candidate_modus
            behaviour["modus_jaccard"] = (
                len(query_modus & candidate_modus) / len(modus_union) if modus_union else 0.0
            )
        if _present(query_deception) or _present(candidate_deception):
            behaviour["deception_method_match"] = bool(
                _present(query_deception) and query_deception == candidate_deception
            )
        if behaviour:
            context["behaviour"] = behaviour

        query_channels = set(parse_list(query_row.get("communication_channel", "")))
        candidate_channels = set(parse_list(candidate_row.get("communication_channel", "")))
        query_primary = query_row.get("primary_communication_channel", "")
        candidate_primary = candidate_row.get("primary_communication_channel", "")
        query_sequence = parse_sequence(query_row.get("communication_sequence", ""))
        candidate_sequence = parse_sequence(candidate_row.get("communication_sequence", ""))
        communication = {}
        if query_channels or candidate_channels:
            channel_union = query_channels | candidate_channels
            communication["shared_channels"] = sorted(query_channels & candidate_channels)
            communication["jaccard"] = (
                len(query_channels & candidate_channels) / len(channel_union)
                if channel_union
                else 0.0
            )
        if _present(query_primary) or _present(candidate_primary):
            communication["primary_channel_match"] = bool(
                _present(query_primary) and query_primary == candidate_primary
            )
        if query_sequence or candidate_sequence:
            communication["sequence_match"] = bool(
                query_sequence and candidate_sequence and query_sequence == candidate_sequence
            )
        if communication:
            context["communication"] = communication

        query_timestamp_value = query_row.get("incident_start_timestamp", "")
        candidate_timestamp_value = candidate_row.get("incident_start_timestamp", "")
        query_timestamp = (
            pd.to_datetime(query_timestamp_value, errors="coerce", utc=True)
            if _present(query_timestamp_value)
            else pd.NaT
        )
        candidate_timestamp = (
            pd.to_datetime(candidate_timestamp_value, errors="coerce", utc=True)
            if _present(candidate_timestamp_value)
            else pd.NaT
        )
        temporal = {}
        if not pd.isna(query_timestamp) and not pd.isna(candidate_timestamp):
            temporal["delta_days"] = abs((candidate_timestamp - query_timestamp).total_seconds()) / 86400
        query_time_of_day = query_row.get("incident_time_of_day", "")
        candidate_time_of_day = candidate_row.get("incident_time_of_day", "")
        if _present(query_time_of_day) or _present(candidate_time_of_day):
            temporal["same_time_of_day"] = bool(
                _present(query_time_of_day) and query_time_of_day == candidate_time_of_day
            )
        if temporal:
            context["temporal"] = temporal

        query_latitude = self._finite_number(query_row.get("incident_latitude", ""))
        query_longitude = self._finite_number(query_row.get("incident_longitude", ""))
        candidate_latitude = self._finite_number(candidate_row.get("incident_latitude", ""))
        candidate_longitude = self._finite_number(candidate_row.get("incident_longitude", ""))
        geographical = {}
        if None not in (query_latitude, query_longitude, candidate_latitude, candidate_longitude):
            geographical["distance_km"] = float(
                haversine_km(
                    query_latitude,
                    query_longitude,
                    candidate_latitude,
                    candidate_longitude,
                )
            )
        for column, label in (
            ("incident_city", "city"),
            ("incident_district", "district"),
            ("incident_state", "state"),
        ):
            query_value = query_row.get(column, "")
            candidate_value = candidate_row.get(column, "")
            if _present(query_value) or _present(candidate_value):
                geographical[f"same_{label}"] = bool(
                    _present(query_value) and query_value == candidate_value
                )
        if geographical:
            context["geographical"] = geographical
        return context

    def explain_complaint(self, query_id, candidate_id):
        """Return identifier and text evidence plus explicitly separate context."""
        if query_id not in self.position:
            raise ValueError(f"Unknown query_id: {query_id}")
        if candidate_id not in self.position:
            raise ValueError(f"Unknown candidate_id: {candidate_id}")
        context = self._cascade_context(query_id, candidate_id)
        query_terms = set(self.bm25.tokens[self.position[query_id]])
        candidate_terms = set(self.bm25.tokens[self.position[candidate_id]])
        return {
            "query_id": query_id,
            "candidate_id": candidate_id,
            "shared_identifiers": sorted(
                self.identifier_values[query_id] & self.identifier_values[candidate_id]
            ),
            "shared_identifier_evidence": self.shared_identifier_evidence(query_id, candidate_id),
            "shared_text_terms": sorted(query_terms & candidate_terms),
            "complaint_text": self.texts[self.position[candidate_id]],
            "behaviour_context": context.get("behaviour", {}),
            "communication_context": context.get("communication", {}),
            "temporal_context": context.get("temporal", {}),
            "geographical_context": context.get("geographical", {}),
        }

    def explain_cascade(self, query_id, k=10):
        """Return cascade reasons and evidence without treating context as cascade input."""
        candidate_ids = self.cascade_identifier_bm25(query_id, k=k)
        identifier_scores = self.identifier_scores(query_id)
        bm25_scores = self.bm25_scores(query_id)
        rows = []
        for rank, candidate_id in enumerate(candidate_ids, start=1):
            row = self.explain_complaint(query_id, candidate_id)
            row.update(
                {
                    "rank": rank,
                    "cascade_reason": (
                        "identifier_match" if candidate_id in identifier_scores else "bm25_fill"
                    ),
                    "identifier_score": identifier_scores.get(candidate_id, 0.0),
                    "bm25_score": bm25_scores.get(candidate_id, 0.0),
                }
            )
            rows.append(row)
        columns = [
            "query_id",
            "candidate_id",
            "rank",
            "cascade_reason",
            "identifier_score",
            "bm25_score",
            "shared_identifiers",
            "shared_identifier_evidence",
            "shared_text_terms",
            "complaint_text",
            "behaviour_context",
            "communication_context",
            "temporal_context",
            "geographical_context",
        ]
        return pd.DataFrame(rows, columns=columns)


def haversine_km(lat1, lon1, lat2, lon2):
    """Calculate haversine distance in kilometres with numpy broadcasting."""
    lat1, lon1, lat2, lon2 = [
        np.radians(np.asarray(value, dtype=float)) for value in (lat1, lon1, lat2, lon2)
    ]
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    a = (
        np.sin(delta_lat / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin(delta_lon / 2) ** 2
    )
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def _prepare_cluster_points(master, require_timestamp=False):
    required = [
        "complaint_id",
        "incident_latitude",
        "incident_longitude",
        "incident_city",
        "incident_district",
        "incident_state",
    ]
    if require_timestamp:
        required.append("incident_start_timestamp")
    _require_columns(master, required, "master")
    points = master.copy()
    points["_latitude"] = pd.to_numeric(points["incident_latitude"], errors="coerce")
    points["_longitude"] = pd.to_numeric(points["incident_longitude"], errors="coerce")
    drop_columns = ["_latitude", "_longitude"]
    if require_timestamp:
        points["_timestamp"] = pd.to_datetime(
            points["incident_start_timestamp"], errors="coerce", utc=True
        )
        drop_columns.append("_timestamp")
    points = points.dropna(subset=drop_columns)
    return points.sort_values("complaint_id").reset_index(drop=True)


def _dbscan_from_adjacency(adjacency, min_samples):
    """Run DBSCAN with the query point included in its own neighbourhood."""
    labels = [None] * len(adjacency)
    cluster_id = 0
    for i in range(len(adjacency)):
        if labels[i] is not None:
            continue
        if len(adjacency[i]) + 1 < min_samples:
            labels[i] = -1
            continue
        cluster_id += 1
        labels[i] = cluster_id
        seeds = deque(adjacency[i])
        while seeds:
            j = seeds.popleft()
            if labels[j] == -1:
                labels[j] = cluster_id
            if labels[j] is not None:
                continue
            labels[j] = cluster_id
            if len(adjacency[j]) + 1 >= min_samples:
                seeds.extend(adjacency[j])
    return np.asarray([-1 if label is None else label for label in labels], dtype=int)


def _cluster_labels(points, eps_km, time_window_days, min_samples):
    if points.empty:
        return np.asarray([], dtype=int)
    latitudes = points["_latitude"].to_numpy(dtype=float)
    longitudes = points["_longitude"].to_numpy(dtype=float)
    timestamps = None
    if time_window_days is not None:
        timestamps = points["_timestamp"].map(lambda value: value.timestamp()).to_numpy(dtype=float)
    adjacency = []
    for i in range(len(points)):
        distances = haversine_km(latitudes[i], longitudes[i], latitudes, longitudes)
        eligible = distances <= eps_km
        if time_window_days is not None:
            eligible &= np.abs(timestamps - timestamps[i]) <= time_window_days * 86400
        eligible[i] = False
        adjacency.append(np.flatnonzero(eligible).tolist())
    return _dbscan_from_adjacency(adjacency, min_samples)


def _cluster_result(points, labels):
    columns = [
        "complaint_id",
        "incident_city",
        "incident_district",
        "incident_state",
        "incident_latitude",
        "incident_longitude",
    ]
    if "incident_start_timestamp" in points.columns:
        columns.append("incident_start_timestamp")
    result = points[columns].copy()
    result["cluster_id"] = labels
    return result


def geographical_clustering(master, eps_km=50.0, min_samples=3):
    """Cluster all eligible master complaints using only geographical features."""
    points = _prepare_cluster_points(master, require_timestamp=False)
    labels = _cluster_labels(points, eps_km, None, min_samples)
    return _cluster_result(points, labels)


def spatiotemporal_clustering(master, eps_km=50.0, time_window_days=7, min_samples=3):
    """Cluster all eligible master complaints using coordinates and timestamps."""
    points = _prepare_cluster_points(master, require_timestamp=True)
    labels = _cluster_labels(points, eps_km, time_window_days, min_samples)
    return _cluster_result(points, labels)


def count_clusters(assignments):
    """Count non-noise clusters, excluding the DBSCAN noise label -1."""
    if assignments.empty:
        return 0
    return int(assignments.loc[assignments["cluster_id"] >= 0, "cluster_id"].nunique())


def write_exploratory_outputs(output_dir, outputs):
    """Write new exploratory CSVs without overwriting existing or frozen files."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    frozen_evaluation_names = {
        "EVALUATION_REPORT.md",
        "retrieval_metrics_by_query.csv",
        "clustering_assignments.csv",
    }
    paths = {}
    for filename in outputs:
        if Path(filename).name != filename:
            raise ValueError(f"Export filename must not contain a directory: {filename}")
        if filename.startswith("LINKAGEX_") or filename in frozen_evaluation_names:
            raise ValueError(f"Refusing to overwrite frozen dataset or evaluation output: {filename}")
        path = output_dir / filename
        if path.exists():
            raise FileExistsError(f"Refusing to overwrite exploratory export: {path}")
        paths[filename] = path
    for filename, frame in outputs.items():
        frame.to_csv(paths[filename], index=False)
    return [str(paths[filename]) for filename in outputs]


def temporal_similarity(master, query_id, window_days=7):
    """Return absolute time differences and a transparent time-window score."""
    _require_columns(
        master,
        ["complaint_id", "incident_start_timestamp", "incident_time_of_day", "incident_city"],
        "master",
    )
    work = master.copy()
    work["_timestamp"] = pd.to_datetime(work["incident_start_timestamp"], errors="coerce", utc=True)
    query_rows = work.loc[work["complaint_id"] == query_id]
    if query_rows.empty or pd.isna(query_rows.iloc[0]["_timestamp"]):
        raise ValueError(f"Query {query_id} has no valid incident_start_timestamp")
    query_time = query_rows.iloc[0]["_timestamp"]
    query_time_of_day = query_rows.iloc[0]["incident_time_of_day"]
    valid = work.dropna(subset=["_timestamp"]).copy()
    delta_seconds = (valid["_timestamp"] - query_time).abs().dt.total_seconds()
    delta_days = delta_seconds / 86400
    within_window = delta_seconds <= window_days * 86400
    valid["delta_hours"] = delta_seconds / 3600
    valid["delta_days"] = delta_days
    valid["within_window"] = within_window
    valid["window_score"] = np.where(within_window, 1.0 / (1.0 + delta_days), 0.0)
    valid["same_time_of_day"] = (
        valid["incident_time_of_day"].eq(query_time_of_day) & _present(query_time_of_day)
    )
    result = valid.loc[
        valid["complaint_id"] != query_id,
        [
            "complaint_id",
            "incident_start_timestamp",
            "incident_city",
            "delta_hours",
            "delta_days",
            "within_window",
            "window_score",
            "same_time_of_day",
        ],
    ].copy()
    return result.sort_values(
        ["within_window", "window_score", "complaint_id"], ascending=[False, False, True]
    ).reset_index(drop=True)


def communication_similarity(master, query_id):
    """Compare multi-label channels, primary channel, and ordered sequence."""
    _require_columns(
        master,
        ["complaint_id", "communication_channel", "primary_communication_channel", "communication_sequence"],
        "master",
    )
    query_rows = master.loc[master["complaint_id"] == query_id]
    if query_rows.empty:
        raise ValueError(f"Unknown query_id: {query_id}")
    query_row = query_rows.iloc[0]
    query_channels = set(parse_list(query_row["communication_channel"]))
    query_primary = query_row["primary_communication_channel"]
    query_sequence = parse_sequence(query_row["communication_sequence"])
    rows = []
    for _, row in master.iterrows():
        cid = row["complaint_id"]
        if cid == query_id:
            continue
        channels = set(parse_list(row["communication_channel"]))
        union = query_channels | channels
        sequence = parse_sequence(row["communication_sequence"])
        rows.append(
            {
                "complaint_id": cid,
                "shared_channels": len(query_channels & channels),
                "jaccard": len(query_channels & channels) / len(union) if union else 0.0,
                "primary_channel_match": _present(query_primary)
                and _present(row["primary_communication_channel"])
                and query_primary == row["primary_communication_channel"],
                "sequence_match": bool(query_sequence) and bool(sequence) and query_sequence == sequence,
                "sequence_position_matches": sum(
                    left == right for left, right in zip(query_sequence, sequence)
                ),
                "candidate_channels": sorted(channels),
            }
        )
    result = pd.DataFrame(rows)
    if result.empty:
        return result
    return result.sort_values(
        ["jaccard", "shared_channels", "primary_channel_match", "sequence_match", "complaint_id"],
        ascending=[False, False, False, False, True],
    ).reset_index(drop=True)


def communication_pattern_summary(master):
    """Return channel mention counts and pairwise channel co-occurrences."""
    mentions = Counter()
    cooccurrences = Counter()
    for value in master["communication_channel"]:
        channels = sorted(set(parse_list(value)))
        mentions.update(channels)
        cooccurrences.update(combinations(channels, 2))
    mention_frame = pd.DataFrame(
        [{"channel": channel, "mentions": count} for channel, count in mentions.most_common()]
    )
    cooccurrence_frame = pd.DataFrame(
        [
            {"channel_a": left, "channel_b": right, "co_occurrences": count}
            for (left, right), count in cooccurrences.most_common()
        ]
    )
    return mention_frame, cooccurrence_frame


def crime_hierarchy_similarity(master, query_id):
    """Compare category, subcategory, and NCRB-head matches using complaint fields."""
    _require_columns(
        master,
        ["complaint_id", "crime_category", "crime_subcategory", "ncrb_crime_head"],
        "master",
    )
    query_rows = master.loc[master["complaint_id"] == query_id]
    if query_rows.empty:
        raise ValueError(f"Unknown query_id: {query_id}")
    query_row = query_rows.iloc[0]
    rows = []
    for _, row in master.iterrows():
        if row["complaint_id"] == query_id:
            continue
        category_match = _present(query_row["crime_category"]) and row["crime_category"] == query_row["crime_category"]
        subcategory_match = _present(query_row["crime_subcategory"]) and row["crime_subcategory"] == query_row["crime_subcategory"]
        ncrb_match = _present(query_row["ncrb_crime_head"]) and row["ncrb_crime_head"] == query_row["ncrb_crime_head"]
        rows.append(
            {
                "complaint_id": row["complaint_id"],
                "crime_category": row["crime_category"],
                "crime_subcategory": row["crime_subcategory"],
                "category_match": category_match,
                "subcategory_match": subcategory_match,
                "ncrb_head_match": ncrb_match,
                "hierarchical_score": int(category_match) + int(subcategory_match) + int(ncrb_match),
            }
        )
    result = pd.DataFrame(rows)
    if result.empty:
        return result
    return result.sort_values(
        ["hierarchical_score", "subcategory_match", "category_match", "complaint_id"],
        ascending=[False, False, False, True],
    ).reset_index(drop=True)


def crime_category_summary(master):
    """Return complaint counts for the category/subcategory hierarchy."""
    _require_columns(master, ["crime_category", "crime_subcategory"], "master")
    work = master.copy()
    work["_crime_category"] = work["crime_category"].replace("", "NOT_CLASSIFIED")
    return (
        work.groupby(["_crime_category", "crime_subcategory"], dropna=False)
        .size()
        .rename("complaints")
        .reset_index()
        .sort_values(["_crime_category", "complaints", "crime_subcategory"], ascending=[True, False, True])
    )


def _victim_work(master, group_column):
    if group_column not in VICTIM_GROUP_COLUMNS:
        raise ValueError(f"Unsupported victim profile grouping: {group_column}")
    _require_columns(master, ["complaint_id", group_column, "crime_category"], "master")
    work = master.copy()
    work[group_column] = work[group_column].replace("", "UNKNOWN")
    work["_crime_category"] = work["crime_category"].replace("", "NOT_CLASSIFIED")
    return work


def victim_profile_summary(master, group_column):
    """Return group counts and crime-category distributions for a victim profile.

    `classified_cybercrime` excludes blank, unclassified, and explicit
    non-cybercrime category labels.
    """
    work = _victim_work(master, group_column)
    summary = (
        work.groupby(group_column, dropna=False)
        .agg(
            complaints=("complaint_id", "count"),
            classified_cybercrime=(
                "_crime_category",
                lambda values: int(sum(_is_classified_cybercrime(value) for value in values)),
            ),
        )
        .reset_index()
        .sort_values("complaints", ascending=False)
    )
    distribution = pd.crosstab(work[group_column], work["_crime_category"], normalize="index")
    return summary, distribution


def victim_profile_association(master, group_column):
    """Return row-normalized descriptive associations without inferential statistics."""
    work = _victim_work(master, group_column)
    counts = pd.crosstab(work[group_column], work["_crime_category"])
    counts = counts.loc[counts.sum(axis=1) > 0, counts.sum(axis=0) > 0]
    if counts.empty or counts.to_numpy().sum() == 0:
        return counts, {"complaints": 0}
    proportions = counts.div(counts.sum(axis=1), axis=0).fillna(0)
    return proportions, {"complaints": int(counts.to_numpy().sum())}


def build_identifier_network(master, min_identifier_occurrences=1):
    """Build a complaint–attacker-identifier bipartite graph from permitted fields only."""
    if min_identifier_occurrences < 1:
        raise ValueError("min_identifier_occurrences must be at least 1")
    _require_columns(master, ["complaint_id"] + list(ATTACKER_FIELDS), "master")
    import networkx as nx

    value_to_cids = defaultdict(set)
    value_fields = defaultdict(set)
    for _, row in master.iterrows():
        cid = row["complaint_id"]
        for field in ATTACKER_FIELDS:
            for value in parse_list(row.get(field, "")):
                if not value:
                    continue
                value_to_cids[value].add(cid)
                value_fields[value].add(field)
    retained = {
        value for value, cids in value_to_cids.items() if len(cids) >= min_identifier_occurrences
    }
    graph = nx.Graph()
    graph.graph["min_identifier_occurrences"] = min_identifier_occurrences
    for value in sorted(retained):
        identifier_node = f"identifier::{value}"
        graph.add_node(
            identifier_node,
            node_type="identifier",
            identifier_value=value,
            attacker_fields=sorted(value_fields[value]),
        )
        for cid in sorted(value_to_cids[value]):
            complaint_node = f"complaint::{cid}"
            if complaint_node not in graph:
                graph.add_node(complaint_node, node_type="complaint", complaint_id=cid)
            graph.add_edge(complaint_node, identifier_node, relation="attacker_identifier", weight=1.0)
    return graph


def identifier_network_communities(master, min_identifier_occurrences=2, seed=42):
    """Return complaint assignments with complaint-only community sizes.

    Communities are exploratory graph groups, not campaign or offender labels.
    """
    import networkx as nx

    graph = build_identifier_network(master, min_identifier_occurrences)
    if graph.number_of_nodes() == 0:
        return graph, pd.DataFrame(columns=["complaint_id", "community_id", "degree", "community_size"])
    if graph.number_of_edges() == 0:
        communities = [{node} for node in graph.nodes]
    else:
        if hasattr(nx.community, "louvain_communities"):
            communities = nx.community.louvain_communities(graph, seed=seed, weight="weight")
        else:
            communities = nx.community.greedy_modularity_communities(graph, weight="weight")
    communities = [set(community) for community in communities]
    communities.sort(key=lambda community: min(community))
    assignment = {
        node: community_id
        for community_id, community in enumerate(communities, start=1)
        for node in community
    }
    community_sizes = Counter(
        assignment[node]
        for node, attributes in graph.nodes(data=True)
        if attributes.get("node_type") == "complaint"
    )
    rows = []
    for node, attributes in graph.nodes(data=True):
        if attributes.get("node_type") != "complaint":
            continue
        rows.append(
            {
                "complaint_id": attributes["complaint_id"],
                "community_id": assignment[node],
                "degree": graph.degree(node),
                "community_size": community_sizes[assignment[node]],
            }
        )
    result = pd.DataFrame(rows).sort_values(["community_id", "complaint_id"]).reset_index(drop=True)
    return graph, result
