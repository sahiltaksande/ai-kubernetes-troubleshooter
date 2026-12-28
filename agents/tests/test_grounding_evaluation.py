import unittest

from copy import deepcopy

from agents.evaluation.evaluators.grounding import (
    evaluate_grounding,
    build_grounding_inputs,
)

from agents.tests.test_deterministic_evaluation import (
    build_result,
)


class TestGroundingEvaluation(unittest.TestCase):

    def setUp(self):

        self.result = build_result()

    def evaluate(self):

        return {
            check.name: check
            for check in evaluate_grounding(
                self.result
            )
        }

    def test_valid_evidence_records(self):

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "passed",
        )

    def test_invalid_evidence_type(self):

        self.result["evidence"] = None

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "error",
        )

    def test_non_dictionary_record(self):

        self.result["evidence"] = ["invalid"]

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "error",
        )

    def test_invalid_evidence_id(self):

        self.result["evidence"][0]["id"] = "E0"

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "error",
        )

    def test_duplicate_evidence_ids(self):

        self.result["evidence"].append(
            deepcopy(self.result["evidence"][0])
        )

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "error",
        )

    def test_missing_tool_name(self):

        del self.result["evidence"][0]["tool"]

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "error",
        )

    def test_empty_tool_name(self):

        self.result["evidence"][0]["tool"] = " "

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "error",
        )

    def test_missing_payload(self):

        del self.result["evidence"][0]["data"]

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "error",
        )

    def test_null_payload(self):

        self.result["evidence"][0]["data"] = None

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "error",
        )

    def test_empty_payload_allowed(self):

        self.result["evidence"][0]["data"] = []

        self.assertEqual(
            self.evaluate()[
                "evidence_record_integrity"
            ].status,
            "passed",
        )

    def test_valid_citation(self):

        self.assertEqual(
            self.evaluate()[
                "citation_integrity"
            ].status,
            "passed",
        )

    def test_unknown_citation(self):

        self.result["report"][
            "supporting_evidence"
        ][0]["evidence_id"] = "E999"

        self.assertEqual(
            self.evaluate()[
                "citation_integrity"
            ].status,
            "failed",
        )

    def test_full_citation_resolution(self):

        self.assertEqual(
            self.evaluate()[
                "citation_resolution_rate"
            ].score,
            1.0,
        )

    def test_partial_citation_resolution(self):

        self.result["report"][
            "supporting_evidence"
        ].append({
            "evidence_id": "E999",
            "observation": "Unknown observation.",
        })

        check = self.evaluate()[
            "citation_resolution_rate"
        ]

        self.assertEqual(check.status, "failed")
        self.assertEqual(check.score, 0.5)

    def test_duplicate_observation(self):

        references = self.result["report"][
            "supporting_evidence"
        ]

        references.append(
            deepcopy(references[0])
        )

        self.assertEqual(
            self.evaluate()[
                "duplicate_observations"
            ].status,
            "failed",
        )

    def test_normalized_duplicate_observation(self):

        self.result["report"][
            "supporting_evidence"
        ].append({
            "evidence_id": "E1",
            "observation": "PODS   ARE READY.",
        })

        self.assertEqual(
            self.evaluate()[
                "duplicate_observations"
            ].status,
            "failed",
        )

    def test_distinct_observations_same_evidence(self):

        self.result["report"][
            "supporting_evidence"
        ].append({
            "evidence_id": "E1",
            "observation": "No pending pods.",
        })

        self.assertEqual(
            self.evaluate()[
                "duplicate_observations"
            ].status,
            "passed",
        )

    def test_no_citations(self):

        self.result["report"][
            "supporting_evidence"
        ] = []

        check = self.evaluate()[
            "citation_resolution_rate"
        ]

        self.assertEqual(check.status, "skipped")
        self.assertIsNone(check.score)

    def test_missing_report(self):

        self.result["report"] = None

        self.assertEqual(
            self.evaluate()[
                "citation_integrity"
            ].status,
            "skipped",
        )

    def test_semantic_grounding_not_claimed(self):

        self.result["report"][
            "supporting_evidence"
        ][0]["observation"] = (
            "Container was OOMKilled."
        )

        checks = self.evaluate()

        self.assertEqual(
            checks["citation_integrity"].status,
            "passed",
        )

        self.assertEqual(
            checks[
                "semantic_evidence_grounding"
            ].status,
            "skipped",
        )

    def test_grounding_input_extraction(self):

        claims = build_grounding_inputs(
            self.result
        )

        self.assertEqual(len(claims), 1)

        self.assertEqual(
            claims[0]["evidence_id"],
            "E1",
        )

        self.assertEqual(
            claims[0]["tool"],
            "list_pods",
        )

        self.assertTrue(
            claims[0]["reference_found"]
        )

        self.assertEqual(
            claims[0]["evidence_payload"],
            {"ready": True},
        )

    def test_unresolved_grounding_input(self):

        self.result["report"][
            "supporting_evidence"
        ][0]["evidence_id"] = "E999"

        claims = build_grounding_inputs(
            self.result
        )

        self.assertFalse(
            claims[0]["reference_found"]
        )

        self.assertIsNone(
            claims[0]["evidence_payload"]
        )

    def test_malformed_evidence_rejects_extraction(self):

        self.result["evidence"] = [
            {"id": "E1"}
        ]

        with self.assertRaises(ValueError):

            build_grounding_inputs(
                self.result
            )

    def test_empty_claim_extraction(self):

        self.result["report"][
            "supporting_evidence"
        ] = []

        self.assertEqual(
            build_grounding_inputs(
                self.result
            ),
            [],
        )

    def test_input_not_modified(self):

        original = deepcopy(self.result)

        evaluate_grounding(self.result)

        build_grounding_inputs(self.result)

        self.assertEqual(
            self.result,
            original,
        )


if __name__ == "__main__":
    unittest.main()
