import inspect
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from colab import linkagex_analysis as lx
except ImportError:
    import linkagex_analysis as lx


def make_row(complaint_id, **changes):
    row = {
        "complaint_id": complaint_id,
        "complaint_text": f"complaint narrative {complaint_id}",
        "behavioural_tags": "[]",
        "modus_operandi": f"behaviour {complaint_id}",
        "deception_method": "",
        "incident_latitude": "20.0",
        "incident_longitude": "73.0",
        "incident_start_timestamp": "2026-01-01T00:00:00+05:30",
        "incident_city": "Incident City",
        "incident_district": "Incident District",
        "incident_state": "Incident State",
        "incident_time_of_day": "Morning",
        "communication_channel": "[]",
        "primary_communication_channel": "",
        "communication_sequence": "",
        "crime_category": "CATEGORY",
        "crime_subcategory": "SUBCATEGORY",
        "ncrb_crime_head": "HEAD",
        "victim_age_group": "26_35",
        "victim_profession": "PROFESSION",
        "victim_entity_type": "INDIVIDUAL",
        "victim_state": "Victim State",
        "victim_city": "Victim City",
        "victim_district": "Victim District",
        "victim_phone_number": "victim-phone",
        "victim_email": "victim@example.test",
        "ground_truth_campaign_id": "",
        "attack_pattern_id": "",
        "spatiotemporal_cluster_id": "",
        "relationship_label": "",
    }
    row.update({field: "[]" for field in lx.ATTACKER_FIELDS})
    row.update(changes)
    return row


def make_master(rows):
    frame = pd.DataFrame(rows)
    template = make_row("template")
    for column in template:
        if column not in frame.columns:
            frame[column] = ""
    return frame


def notebook():
    path = Path(__file__).with_name("LinkageX_V3_Analysis.ipynb")
    return json.loads(path.read_text(encoding="utf-8"))


class ColabAnalysisTests(unittest.TestCase):
    def test_clustering_api_has_no_ground_truth_cohort_parameter(self):
        for function in (lx.geographical_clustering, lx.spatiotemporal_clustering):
            self.assertNotIn("evaluation_ids", inspect.signature(function).parameters)

    def test_clustering_ignores_ground_truth_columns(self):
        rows = [
            make_row("A", incident_start_timestamp="2026-01-01T00:00:00+05:30"),
            make_row("B", incident_start_timestamp="2026-01-01T01:00:00+05:30"),
            make_row("C", incident_start_timestamp="2026-01-01T02:00:00+05:30"),
        ]
        master = make_master(rows)
        changed = master.copy()
        changed["ground_truth_campaign_id"] = "CAMPAIGN_X"
        changed["attack_pattern_id"] = "PATTERN_X"
        changed["spatiotemporal_cluster_id"] = "STC_X"
        changed["relationship_label"] = "RELATED_BY_DESIGN"
        for function in (lx.geographical_clustering, lx.spatiotemporal_clustering):
            expected = function(master, min_samples=1)
            pd.testing.assert_frame_equal(expected, function(changed, min_samples=1))
            without_annotations = master.drop(
                columns=["ground_truth_campaign_id", "attack_pattern_id", "spatiotemporal_cluster_id", "relationship_label"]
            )
            pd.testing.assert_frame_equal(expected, function(without_annotations, min_samples=1))

    def test_geo_clustering_does_not_require_valid_timestamps(self):
        master = make_master(
            [
                make_row("A", incident_start_timestamp=""),
                make_row("B", incident_start_timestamp="not-a-date"),
            ]
        )
        geo = lx.geographical_clustering(master, min_samples=1)
        st = lx.spatiotemporal_clustering(master, min_samples=1)
        self.assertEqual(set(geo["complaint_id"]), {"A", "B"})
        self.assertTrue(st.empty)
        without_timestamp = master.drop(columns=["incident_start_timestamp"])
        geo_without_timestamp = lx.geographical_clustering(without_timestamp, min_samples=1)
        self.assertEqual(set(geo_without_timestamp["complaint_id"]), {"A", "B"})
        with self.assertRaises(ValueError):
            lx.spatiotemporal_clustering(without_timestamp, min_samples=1)

    def test_count_clusters_excludes_noise(self):
        assignments = pd.DataFrame({"cluster_id": [-1, 1, 1, 2, 2, 2]})
        self.assertEqual(lx.count_clusters(assignments), 2)
        self.assertEqual(lx.count_clusters(assignments.iloc[0:0]), 0)

    def test_retrieval_is_independent_of_ground_truth_columns(self):
        master = make_master(
            [
                make_row("A", attacker_phone_numbers='["+1000"]'),
                make_row("B", attacker_phone_numbers='["+1000"]'),
            ]
        )
        changed = master.copy()
        changed["ground_truth_campaign_id"] = "CAMPAIGN_X"
        changed["attack_pattern_id"] = "PATTERN_X"
        changed["relationship_label"] = "RELATED_BY_DESIGN"
        first = lx.HybridRetriever(master)
        second = lx.HybridRetriever(changed)
        self.assertEqual(first.signal_rankings("A"), second.signal_rankings("A"))

    def test_negative_and_zero_dense_embedding_scores_are_retained(self):
        retriever = lx.HybridRetriever.__new__(lx.HybridRetriever)
        retriever.ids = ["Q", "POS", "NEG", "ZERO"]
        retriever.position = {cid: index for index, cid in enumerate(retriever.ids)}
        retriever.semantic_matrix = np.asarray(
            [[1.0, 0.0], [0.5, 0.8660254], [-0.5, 0.8660254], [0.0, 1.0]]
        )
        scores = retriever.semantic_scores("Q")
        self.assertNotIn("Q", scores)
        self.assertLess(scores["NEG"], 0)
        self.assertIn("ZERO", scores)
        self.assertEqual(scores["ZERO"], 0.0)

    def test_empty_sequence_and_primary_values_do_not_match(self):
        master = make_master([make_row("Q"), make_row("C")])
        result = lx.communication_similarity(master, "Q")
        self.assertFalse(bool(result.iloc[0]["sequence_match"]))
        self.assertFalse(bool(result.iloc[0]["primary_channel_match"]))

    def test_matching_nonempty_sequence_still_matches(self):
        rows = [
            make_row("Q", communication_sequence="SMS->WHATSAPP"),
            make_row("C", communication_sequence="SMS->WHATSAPP"),
        ]
        result = lx.communication_similarity(make_master(rows), "Q")
        self.assertTrue(bool(result.iloc[0]["sequence_match"]))

    def test_victim_profile_rejects_incident_geography(self):
        master = make_master([make_row("A")])
        for column in ("incident_state", "incident_city", "incident_district"):
            with self.assertRaises(ValueError):
                lx.victim_profile_summary(master, column)

    def test_victim_association_is_descriptive_and_row_normalized(self):
        master = make_master(
            [
                make_row("A", victim_state="State A", crime_category="CAT_A"),
                make_row("B", victim_state="State A", crime_category="CAT_B"),
                make_row("C", victim_state="State B", crime_category="CAT_A"),
            ]
        )
        table, association = lx.victim_profile_association(master, "victim_state")
        self.assertEqual(association, {"complaints": 3})
        self.assertNotIn("p_value", association)
        self.assertNotIn("chi2", association)
        self.assertTrue(np.allclose(table.sum(axis=1), 1.0))

    def test_notebook_uses_victim_geography(self):
        victim_cells = [
            "".join(cell["source"])
            for cell in notebook()["cells"]
            if "for group_column" in "".join(cell["source"])
        ]
        self.assertTrue(victim_cells)
        self.assertIn("victim_state", victim_cells[0])
        self.assertNotIn("incident_state", victim_cells[0])

    def test_network_community_size_counts_complaints_only(self):
        master = make_master(
            [
                make_row("A", attacker_phone_numbers='["+1000"]'),
                make_row("B", attacker_phone_numbers='["+1000"]'),
            ]
        )
        _, assignments = lx.identifier_network_communities(master, min_identifier_occurrences=1)
        self.assertEqual(len(assignments), 2)
        for _, row in assignments.iterrows():
            expected = int((assignments["community_id"] == row["community_id"]).sum())
            self.assertEqual(row["community_size"], expected)

    def test_network_excludes_victim_contact_identifiers(self):
        rows = [make_row("A"), make_row("B")]
        for row in rows:
            row["victim_phone_number"] = "shared-victim-phone"
            row["victim_email"] = "shared-victim@example.test"
        graph = lx.build_identifier_network(make_master(rows), min_identifier_occurrences=1)
        self.assertEqual(graph.number_of_nodes(), 0)

    def test_export_refuses_overwrite_and_preserves_original(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "exploratory.csv"
            lx.write_exploratory_outputs(directory, {"exploratory.csv": pd.DataFrame({"value": [1]})})
            original = output.read_bytes()
            with self.assertRaises(FileExistsError):
                lx.write_exploratory_outputs(directory, {"exploratory.csv": pd.DataFrame({"value": [2]})})
            self.assertEqual(output.read_bytes(), original)

    def test_export_refuses_frozen_and_nested_filenames(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                lx.write_exploratory_outputs(
                    directory, {"LINKAGEX_MASTER_CASES_V3.csv": pd.DataFrame({"value": [1]})}
                )
            with self.assertRaises(ValueError):
                lx.write_exploratory_outputs(
                    directory, {"LINKAGEX_MASTER_CASES_5000_V3.xlsx": pd.DataFrame({"value": [1]})}
                )
            with self.assertRaises(ValueError):
                lx.write_exploratory_outputs(directory, {"nested/output.csv": pd.DataFrame({"value": [1]})})

    def test_identifier_policy_and_exploratory_status_are_documented(self):
        documentation = lx.__doc__ + lx.HybridRetriever.__doc__
        self.assertIn("frozen pairwise", documentation)
        self.assertIn("annotation-aligned", documentation)
        self.assertIn("exploratory", documentation.lower())
        readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
        self.assertIn("not annotation-aligned", readme)

    def test_notebook_separates_clustering_from_evaluation_join(self):
        cells = notebook()["cells"]
        code_text = "\n".join("".join(cell["source"]) for cell in cells if cell["cell_type"] == "code")
        self.assertNotIn("evaluation_ids", code_text)
        clustering_cell = next(
            "".join(cell["source"])
            for cell in cells
            if cell["cell_type"] == "code" and "geo_assignments = " in "".join(cell["source"])
        )
        self.assertNotIn('data["clusters"]', clustering_cell)
        evaluation_cell = next(
            "".join(cell["source"])
            for cell in cells
            if cell["cell_type"] == "code" and "evaluation_join = " in "".join(cell["source"])
        )
        self.assertIn("spatiotemporal_cluster_id", evaluation_cell)
        all_text = "\n".join("".join(cell["source"]) for cell in cells)
        self.assertIn("not a benchmark evaluation", all_text)

    def test_shared_identifier_evidence_uses_complaint_specific_fields(self):
        master = make_master(
            [
                make_row(
                    "Q",
                    attacker_phone_numbers='["SHARED"]',
                    attacker_email_addresses='["SHARED"]',
                ),
                make_row(
                    "C",
                    attacker_email_addresses='["SHARED"]',
                    attacker_bank_accounts='["SHARED"]',
                ),
                make_row("OTHER", attacker_crypto_wallets='["SHARED"]'),
            ]
        )
        retriever = lx.HybridRetriever(master)
        self.assertEqual(
            retriever.shared_identifier_evidence("Q", "C"),
            [
                {
                    "identifier": "SHARED",
                    "query_fields": ["attacker_email_addresses", "attacker_phone_numbers"],
                    "candidate_fields": ["attacker_bank_accounts", "attacker_email_addresses"],
                }
            ],
        )

    def test_victim_summary_excludes_explicit_non_cybercrime_record(self):
        master = make_master(
            [
                make_row("CYBER", victim_age_group="26_35", crime_category="FINANCIAL_CYBER_FRAUD"),
                make_row("NON_CYBER", victim_age_group="26_35", crime_category="NON_CYBERCRIME"),
                make_row("BLANK", victim_age_group="26_35", crime_category=""),
            ]
        )
        summary, _ = lx.victim_profile_summary(master, "victim_age_group")
        row = summary.iloc[0]
        self.assertEqual(row["complaints"], 3)
        self.assertEqual(row["classified_cybercrime"], 1)

    def test_behaviour_heuristic_documentation_is_explicit(self):
        formula = "tag overlap + modus-operandi Jaccard similarity + exact deception-method match"
        documentation = lx.HybridRetriever.behaviour_scores.__doc__
        self.assertIn(formula, documentation)
        self.assertIn("uncalibrated", documentation)
        self.assertIn("not a selected final weighting strategy", documentation)
        readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
        self.assertIn(formula, readme)
        notebook_text = "\n".join("".join(cell["source"]) for cell in notebook()["cells"])
        self.assertIn(formula, notebook_text)

    def test_cascade_replays_identifier_then_bm25_with_provenance(self):
        master = make_master(
            [
                make_row("Q", complaint_text="shared alpha beta", attacker_phone_numbers='["SHARED"]'),
                make_row("A", complaint_text="shared alpha gamma", attacker_phone_numbers='["SHARED"]'),
                make_row("B", complaint_text="shared alpha delta"),
                make_row("C", complaint_text="unrelated words"),
            ]
        )
        retriever = lx.HybridRetriever(master)
        self.assertEqual(retriever.cascade_identifier_bm25("Q", k=3), ["A", "B"])
        self.assertEqual(retriever.cascade_rank("Q", k=3), ["A", "B"])
        explanations = retriever.explain_cascade("Q", k=3)
        self.assertEqual(explanations["candidate_id"].tolist(), ["A", "B"])
        self.assertEqual(explanations["cascade_reason"].tolist(), ["identifier_match", "bm25_fill"])
        first = explanations.iloc[0]
        self.assertEqual(first["shared_identifiers"], ["SHARED"])
        self.assertEqual(
            first["shared_identifier_evidence"],
            [
                {
                    "identifier": "SHARED",
                    "query_fields": ["attacker_phone_numbers"],
                    "candidate_fields": ["attacker_phone_numbers"],
                }
            ],
        )
        self.assertEqual(first["shared_text_terms"], ["alpha", "shared"])
        self.assertEqual(explanations.iloc[1]["shared_identifiers"], [])
        self.assertIn("alpha", explanations.iloc[1]["shared_text_terms"])

    def test_cascade_explanations_handle_empty_optional_context(self):
        required = ["complaint_id", "complaint_text", "behavioural_tags", "modus_operandi", "deception_method"]
        rows = []
        for complaint_id, text, identifier in (
            ("Q", "alpha query", "SHARED"),
            ("A", "beta candidate", "SHARED"),
        ):
            row = {column: "" for column in required + list(lx.ATTACKER_FIELDS)}
            row.update(
                complaint_id=complaint_id,
                complaint_text=text,
                behavioural_tags="[]",
                attacker_phone_numbers=f'["{identifier}"]',
            )
            rows.append(row)
        frame = pd.DataFrame(rows)
        for column in (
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
        ):
            frame[column] = pd.NA
        retriever = lx.HybridRetriever(frame)
        explanation = retriever.explain_complaint("Q", "A")
        self.assertEqual(explanation["shared_text_terms"], [])
        for field in (
            "behaviour_context",
            "communication_context",
            "temporal_context",
            "geographical_context",
        ):
            self.assertEqual(explanation[field], {})
        self.assertEqual(retriever.cascade_identifier_bm25("Q", k=1), ["A"])
        self.assertTrue(retriever.explain_cascade("Q", k=0).empty)
        with self.assertRaises(ValueError):
            retriever.explain_cascade("UNKNOWN")

    def test_cascade_explanations_ignore_every_master_annotation_field(self):
        master = make_master(
            [
                make_row("Q", complaint_text="shared alpha", attacker_phone_numbers='["SHARED"]'),
                make_row("A", complaint_text="shared beta", attacker_phone_numbers='["SHARED"]'),
                make_row("B", complaint_text="shared gamma"),
            ]
        )
        annotation_columns = [
            "ground_truth_campaign_id",
            "synthetic_scenario_id",
            "attack_pattern_id",
            "spatiotemporal_cluster_id",
            "reported_digital_identifiers",
            "psychological_manipulation_tactics",
            "relationship_label",
        ]
        for column in annotation_columns:
            if column not in master.columns:
                master[column] = ""
        retriever = lx.HybridRetriever(master)
        expected_rank = retriever.cascade_identifier_bm25("Q", k=3)
        expected_explanations = retriever.explain_cascade("Q", k=3)
        for column in annotation_columns:
            changed = master.copy()
            changed[column] = "CHANGED_ANNOTATION"
            changed_retriever = lx.HybridRetriever(changed)
            self.assertEqual(changed_retriever.cascade_identifier_bm25("Q", k=3), expected_rank)
            pd.testing.assert_frame_equal(
                changed_retriever.explain_cascade("Q", k=3), expected_explanations
            )
        without_annotations = master.drop(columns=annotation_columns)
        reduced_retriever = lx.HybridRetriever(without_annotations)
        self.assertEqual(reduced_retriever.cascade_identifier_bm25("Q", k=3), expected_rank)
        pd.testing.assert_frame_equal(
            reduced_retriever.explain_cascade("Q", k=3), expected_explanations
        )

    def test_cascade_context_does_not_change_ranking(self):
        rows = [
            make_row(
                "Q",
                complaint_text="shared alpha",
                behavioural_tags='["TAG_Q"]',
                incident_start_timestamp="2026-01-01T00:00:00+05:30",
            ),
            make_row(
                "A",
                complaint_text="shared beta",
                behavioural_tags='["TAG_A"]',
                communication_channel='["PHONE_CALL"]',
                incident_start_timestamp="2026-01-02T00:00:00+05:30",
            ),
            make_row("B", complaint_text="shared gamma"),
        ]
        master = make_master(rows)
        changed = master.copy()
        changed["behavioural_tags"] = '["DIFFERENT"]'
        changed["communication_channel"] = '["DIFFERENT"]'
        changed["incident_start_timestamp"] = "not-a-date"
        changed["incident_latitude"] = ""
        changed["incident_longitude"] = ""
        first = lx.HybridRetriever(master)
        second = lx.HybridRetriever(changed)
        self.assertEqual(first.cascade_identifier_bm25("Q", k=3), second.cascade_identifier_bm25("Q", k=3))
        self.assertNotEqual(
            first.explain_complaint("Q", "A")["behaviour_context"],
            second.explain_complaint("Q", "A")["behaviour_context"],
        )

    def test_complaint_viewer_notebook_is_master_only(self):
        path = Path(__file__).with_name("LinkageX_Complaint_Explanation.ipynb")
        viewer = json.loads(path.read_text(encoding="utf-8"))
        code = "\n".join(
            "".join(cell["source"]) for cell in viewer["cells"] if cell["cell_type"] == "code"
        )
        self.assertIn('QUERY_ID = "LXM-0014"', code)
        self.assertIn("explain_cascade", code)
        self.assertIn("master_path", code)
        self.assertIn("select_viewer_input_columns", code)
        self.assertNotIn("load_v3_data", code)
        self.assertNotIn("PAIRWISE", code.upper())
        self.assertNotIn("LINKAGEX_SPLITS", code.upper())
        all_text = "\n".join("".join(cell["source"]) for cell in viewer["cells"])
        self.assertIn("not a benchmark evaluation", all_text)

        master = make_master([make_row("Q"), make_row("A")])
        forbidden_columns = {
            "ground_truth_campaign_id",
            "synthetic_scenario_id",
            "attack_pattern_id",
            "spatiotemporal_cluster_id",
            "reported_digital_identifiers",
            "psychological_manipulation_tactics",
            "relationship_label",
        }
        for column in forbidden_columns:
            master[column] = "FORBIDDEN"
        self.assertTrue(forbidden_columns.isdisjoint(lx.VIEWER_INPUT_COLUMNS))
        retriever = lx.HybridRetriever(lx.select_viewer_input_columns(master))
        self.assertTrue(forbidden_columns.isdisjoint(retriever.master.columns))
        self.assertTrue(set(retriever.master.columns).issubset(set(lx.VIEWER_INPUT_COLUMNS)))


if __name__ == "__main__":
    unittest.main()
