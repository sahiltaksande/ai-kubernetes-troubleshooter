import unittest
from copy import deepcopy

from pydantic import ValidationError

from agents.schemas import IncidentReport
from agents.report_validator import (
    validate_report,
    ReportValidationError
)


class TestReportValidator(unittest.TestCase):

    def setUp(self):

        self.evidence = [
            {"id": "E1", "tool": "list_pods"},
            {"id": "E2", "tool": "get_pod_events"}
        ]

        self.data = {
            "investigation_type": "incident",
            "incident_status": "active",
            "severity": "critical",
            "summary": "Container image pull failure.",
            "affected_resources": [
                {
                    "kind": "Pod",
                    "name": "test-pod",
                    "namespace": "devsecops"
                }
            ],
            "observed_symptoms": ["ImagePullBackOff"],
            "root_cause": "Container image tag does not exist.",
            "root_cause_status": "confirmed",
            "confidence": "high",
            "supporting_evidence": [
                {
                    "evidence_id": "E1",
                    "observation": "Pod is in ImagePullBackOff."
                },
                {
                    "evidence_id": "E2",
                    "observation": "Image manifest was not found."
                }
            ],
            "recommended_remediation": [
                {
                    "action": "Use a verified image version.",
                    "rationale": "The configured image is unavailable."
                }
            ],
            "recovery_verification_steps": [
                "Verify pod readiness.",
                "Verify deployment availability."
            ],
            "limitations": [
                "Application-level health has not been verified."
            ]
        }

    def build_report(self, **changes):

        data = deepcopy(self.data)
        data.update(changes)

        return IncidentReport.model_validate(data)

    def test_valid_report(self):

        report = self.build_report()

        self.assertEqual(
            validate_report(report, self.evidence),
            report
        )

    def test_unknown_evidence(self):

        report = self.build_report(
            supporting_evidence=[
                {
                    "evidence_id": "E99",
                    "observation": "Uncollected evidence."
                }
            ]
        )

        with self.assertRaises(ReportValidationError):
            validate_report(report, self.evidence)

    def test_confirmed_without_evidence(self):

        report = self.build_report(
            supporting_evidence=[]
        )

        with self.assertRaises(ReportValidationError):
            validate_report(report, [])

    def test_missing_root_cause(self):

        report = self.build_report(root_cause=None)

        with self.assertRaises(ReportValidationError):
            validate_report(report, self.evidence)

    def test_unknown_root_cause_high_confidence(self):

        report = self.build_report(
            root_cause=None,
            root_cause_status="unknown"
        )

        with self.assertRaises(ReportValidationError):
            validate_report(report, self.evidence)

    def test_recovered_without_recovery_investigation(self):

        report = self.build_report(
            incident_status="recovered"
        )

        with self.assertRaises(ReportValidationError):
            validate_report(report, self.evidence)

    def test_invalid_severity(self):

        with self.assertRaises(ValidationError):
            self.build_report(severity="extreme")

    def test_unexpected_field(self):

        with self.assertRaises(ValidationError):
            self.build_report(remediation_executed=True)

    def test_valid_health_check(self):

        report = self.build_report(
            investigation_type="health_check",
            incident_status="healthy",
            severity="info",
            root_cause=None,
            root_cause_status="not_applicable",
            observed_symptoms=[],
            recommended_remediation=[]
        )

        self.assertEqual(
            validate_report(report, self.evidence),
            report
        )

    def test_missing_evidence_without_limitations(self):

        report = self.build_report(
            incident_status="unknown",
            root_cause=None,
            root_cause_status="unknown",
            confidence="low",
            supporting_evidence=[],
            limitations=[]
        )

        with self.assertRaises(ReportValidationError):
            validate_report(report, [])


if __name__ == "__main__":
    unittest.main()
