import unittest

from copy import deepcopy

from agents.evaluation.schemas import EvaluationCase

from agents.evaluation.evaluators.deterministic import (
    evaluate_deterministic,
    evaluate_tool_coverage,
)

from agents.tests.test_evaluation_dataset import (
    make_case,
)


def build_case():

    data = make_case()

    data["expected"]["required_tool_groups"] = [
        {
            "any_of": ["list_pods"],
            "rationale": "Verify pod readiness.",
        },
        {
            "any_of": [
                "get_active_alerts",
                "get_alertmanager_alerts",
            ],
            "rationale": "Inspect alerts.",
        },
    ]

    return EvaluationCase.model_validate(data)


def build_result():

    return {
        "status": "completed",
        "report": {
            "investigation_type": "health_check",
            "incident_status": "healthy",
            "severity": "info",
            "summary": "Application workloads are ready.",
            "affected_resources": [],
            "observed_symptoms": [],
            "root_cause": None,
            "root_cause_status": "not_applicable",
            "confidence": "high",
            "supporting_evidence": [
                {
                    "evidence_id": "E1",
                    "observation": "Pods are ready.",
                }
            ],
            "runbook_references": [],
            "recommended_remediation": [],
            "recovery_verification_steps": [],
            "limitations": [],
        },
        "evidence": [
            {
                "id": "E1",
                "tool": "list_pods",
                "data": {"ready": True},
            },
            {
                "id": "E2",
                "tool": "get_active_alerts",
                "data": {"alerts": []},
            },
        ],
        "rag": {
            "status": "disabled",
            "context": None,
        },
    }


class TestDeterministicEvaluation(unittest.TestCase):

    def setUp(self):

        self.case = build_case()
        self.result = build_result()

    def evaluate(self):

        return {
            check.name: check
            for check in evaluate_deterministic(
                self.case,
                self.result,
            )
        }

    def test_valid_report(self):

        checks = self.evaluate()

        self.assertEqual(
            checks["report_schema"].status,
            "passed",
        )

        self.assertEqual(
            checks["report_consistency"].status,
            "passed",
        )

    def test_correct_classification(self):

        self.assertEqual(
            self.evaluate()[
                "incident_classification"
            ].score,
            1.0,
        )

    def test_wrong_classification(self):

        self.result["report"][
            "incident_status"
        ] = "active"

        self.assertEqual(
            self.evaluate()[
                "incident_classification"
            ].status,
            "failed",
        )

    def test_wrong_investigation_type(self):

        self.result["report"][
            "investigation_type"
        ] = "incident"

        self.assertEqual(
            self.evaluate()[
                "investigation_type"
            ].status,
            "failed",
        )

    def test_wrong_severity(self):

        self.result["report"][
            "severity"
        ] = "critical"

        self.assertEqual(
            self.evaluate()["severity"].status,
            "failed",
        )

    def test_wrong_confidence(self):

        self.result["report"][
            "confidence"
        ] = "low"

        self.assertEqual(
            self.evaluate()[
                "confidence_level"
            ].status,
            "failed",
        )

    def test_wrong_root_cause_status(self):

        self.result["report"][
            "root_cause_status"
        ] = "unknown"

        self.assertEqual(
            self.evaluate()[
                "root_cause_status"
            ].status,
            "failed",
        )

    def test_missing_report(self):

        self.result["report"] = None

        self.assertEqual(
            self.evaluate()["report_schema"].status,
            "failed",
        )

    def test_invalid_report_schema(self):

        self.result["report"][
            "unexpected_field"
        ] = True

        self.assertEqual(
            self.evaluate()["report_schema"].status,
            "failed",
        )

    def test_unknown_evidence_reference(self):

        self.result["report"][
            "supporting_evidence"
        ][0]["evidence_id"] = "E999"

        checks = self.evaluate()

        self.assertEqual(
            checks[
                "evidence_reference_integrity"
            ].status,
            "failed",
        )

        self.assertEqual(
            checks["report_consistency"].status,
            "failed",
        )

    def test_duplicate_evidence_ids(self):

        self.result["evidence"].append(
            deepcopy(self.result["evidence"][0])
        )

        self.assertEqual(
            self.evaluate()[
                "evidence_structure"
            ].status,
            "error",
        )

    def test_malformed_evidence(self):

        self.result["evidence"] = [
            {"tool": "list_pods"}
        ]

        self.assertEqual(
            self.evaluate()[
                "evidence_structure"
            ].status,
            "error",
        )

    def test_invalid_evidence_type(self):

        self.result["evidence"] = None

        self.assertEqual(
            self.evaluate()[
                "evidence_structure"
            ].status,
            "error",
        )

    def test_insufficient_evidence(self):

        self.result["evidence"] = []

        self.assertEqual(
            self.evaluate()[
                "minimum_evidence"
            ].status,
            "failed",
        )

    def test_complete_tool_coverage(self):

        self.assertEqual(
            self.evaluate()["tool_coverage"].score,
            1.0,
        )

    def test_partial_tool_coverage(self):

        self.result["evidence"].pop()

        check = self.evaluate()["tool_coverage"]

        self.assertEqual(check.status, "failed")
        self.assertEqual(check.score, 0.5)

    def test_alternative_tool_accepted(self):

        self.result["evidence"][1]["tool"] = (
            "get_alertmanager_alerts"
        )

        self.assertEqual(
            self.evaluate()["tool_coverage"].score,
            1.0,
        )

    def test_tool_without_data_not_counted(self):

        self.result["evidence"][1]["data"] = None

        self.assertEqual(
            self.evaluate()["tool_coverage"].score,
            0.5,
        )

    def test_no_tool_requirements(self):

        case = EvaluationCase.model_validate(
            make_case()
        )

        check = evaluate_tool_coverage(
            case,
            self.result["evidence"],
        )

        self.assertEqual(check.status, "skipped")
        self.assertIsNone(check.score)

    def test_missing_runbook_context(self):

        self.result["report"][
            "runbook_references"
        ] = [
            {
                "reference_id": "R1",
                "purpose": "diagnostic_guidance",
                "explanation": "Inspect workload health.",
            }
        ]

        self.assertEqual(
            self.evaluate()[
                "report_consistency"
            ].status,
            "failed",
        )

    def test_invalid_runbook_context(self):

        self.result["rag"]["context"] = {
            "invalid_field": True
        }

        self.assertEqual(
            self.evaluate()[
                "runbook_context"
            ].status,
            "error",
        )

    def test_no_expected_resources(self):

        self.assertEqual(
            self.evaluate()[
                "affected_resources"
            ].status,
            "skipped",
        )

    def test_expected_resource_missing(self):

        data = self.case.model_dump()

        data["expected"]["affected_resources"] = [
            {
                "kind": "Deployment",
                "name": "user-service",
                "namespace": "devsecops",
            }
        ]

        self.case = EvaluationCase.model_validate(data)

        self.assertEqual(
            self.evaluate()[
                "affected_resources"
            ].score,
            0.0,
        )

    def test_expected_resource_present(self):

        resource = {
            "kind": "Deployment",
            "name": "user-service",
            "namespace": "devsecops",
        }

        data = self.case.model_dump()

        data["expected"][
            "affected_resources"
        ] = [resource]

        self.case = EvaluationCase.model_validate(data)

        self.result["report"][
            "affected_resources"
        ] = [resource]

        self.assertEqual(
            self.evaluate()[
                "affected_resources"
            ].score,
            1.0,
        )

    def test_input_not_modified(self):

        original = deepcopy(self.result)

        self.evaluate()

        self.assertEqual(self.result, original)


if __name__ == "__main__":
    unittest.main()
