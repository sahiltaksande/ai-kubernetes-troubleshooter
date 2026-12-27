import json
import unittest

from agents.schemas import IncidentReport

from agents.report_validator import (
    validate_report,
    ReportValidationError,
)

from agents.report_generator import ReportGenerator

from agents.investigation_prompt import (
    build_investigation_prompt,
)

from agents.rag_metrics import summarize_rag
from agents.rag_schemas import AgentRAGResult

from agents.tests.rag_fixture import make_rag_result


class TestRAGReportIntegration(unittest.TestCase):

    def setUp(self):

        self.rag = make_rag_result()

        self.evidence = [
            {
                "id": "E1",
                "tool": "get_pod_details"
            }
        ]

    def make_report(self, references):

        return IncidentReport.model_validate({
            "investigation_type": "incident",
            "incident_status": "active",
            "severity": "critical",
            "summary": "Container memory failure.",
            "affected_resources": [],
            "observed_symptoms": ["OOMKilled"],
            "root_cause": "Container memory limit exceeded.",
            "root_cause_status": "suspected",
            "confidence": "medium",
            "supporting_evidence": [
                {
                    "evidence_id": "E1",
                    "observation": "Container terminated."
                }
            ],
            "runbook_references": [
                {
                    "reference_id": reference,
                    "purpose": "diagnostic_guidance",
                    "explanation": "Guided memory diagnostics."
                }
                for reference in references
            ],
            "recommended_remediation": [],
            "recovery_verification_steps": [],
            "limitations": [
                "Memory metrics require verification."
            ]
        })

    def test_valid_runbook_reference(self):

        report = self.make_report(["R1"])

        self.assertEqual(
            validate_report(
                report,
                self.evidence,
                runbook_context=self.rag.context
            ),
            report
        )

    def test_unknown_reference_rejected(self):

        with self.assertRaises(
            ReportValidationError
        ) as error:

            validate_report(
                self.make_report(["R99"]),
                self.evidence,
                runbook_context=self.rag.context
            )

        self.assertIn(
            "UNKNOWN_RUNBOOK_REFERENCE",
            error.exception.codes
        )

    def test_duplicate_reference_rejected(self):

        with self.assertRaises(
            ReportValidationError
        ) as error:

            validate_report(
                self.make_report(["R1", "R1"]),
                self.evidence,
                runbook_context=self.rag.context
            )

        self.assertIn(
            "DUPLICATE_RUNBOOK_REFERENCE",
            error.exception.codes
        )

    def test_reference_without_context_rejected(self):

        with self.assertRaises(
            ReportValidationError
        ) as error:

            validate_report(
                self.make_report(["R1"]),
                self.evidence
            )

        self.assertIn(
            "RUNBOOK_CONTEXT_UNAVAILABLE",
            error.exception.codes
        )

    def test_mcp_only_report(self):

        report = self.make_report([])

        self.assertEqual(
            validate_report(
                report,
                self.evidence
            ),
            report
        )

    def test_runbook_cannot_replace_evidence(self):

        report = self.make_report(["R1"])

        report.supporting_evidence = []

        with self.assertRaises(
            ReportValidationError
        ) as error:

            validate_report(
                report,
                [],
                runbook_context=self.rag.context
            )

        self.assertIn(
            "ROOT_CAUSE_EVIDENCE_MISSING",
            error.exception.codes
        )

    def test_investigation_receives_context(self):

        payload = json.loads(
            build_investigation_prompt(
                "Investigate OOMKilled",
                self.rag
            )
        )

        self.assertEqual(
            payload["operational_runbook_knowledge"]["context"],
            self.rag.context.context
        )

    def test_report_receives_same_context(self):

        payload = json.loads(
            ReportGenerator.build_prompt(
                "Investigate OOMKilled",
                self.evidence,
                runbook_context=self.rag.context
            )
        )

        knowledge = payload[
            "operational_runbook_knowledge"
        ]

        self.assertEqual(
            knowledge["context"],
            self.rag.context.context
        )

        self.assertEqual(
            knowledge["allowed_reference_ids"],
            ["R1"]
        )

        self.assertEqual(
            payload["diagnostic_evidence"],
            self.evidence
        )

    def test_report_without_rag_context(self):

        payload = json.loads(
            ReportGenerator.build_prompt(
                "Investigate OOMKilled",
                self.evidence
            )
        )

        self.assertNotIn(
            "operational_runbook_knowledge",
            payload
        )

    def test_parse_response_validates_citations(self):

        report = self.make_report(["R99"])

        with self.assertRaises(
            ReportValidationError
        ):

            ReportGenerator.parse_response(
                report.model_dump_json(),
                self.evidence,
                runbook_context=self.rag.context
            )

    def test_successful_retrieval_metrics(self):

        metrics = summarize_rag(self.rag)

        self.assertEqual(
            metrics["embedding_requests"], 1
        )

        self.assertEqual(
            metrics["available_runbook_references"], 1
        )

        self.assertGreater(
            metrics["estimated_context_tokens"], 0
        )

    def test_disabled_retrieval_metrics(self):

        metrics = summarize_rag(
            AgentRAGResult(status="disabled")
        )

        self.assertEqual(
            metrics["embedding_requests"], 0
        )

    def test_failed_usage_is_unknown(self):

        metrics = summarize_rag(
            AgentRAGResult(
                status="failed",
                retrieval_requests=1,
                error_code="RAG_RETRIEVAL_FAILED"
            )
        )

        self.assertIsNone(
            metrics["embedding_requests"]
        )

        self.assertIsNone(
            metrics["embedding_api_attempts"]
        )

    def test_unfinished_retrieval_metrics(self):

        metrics = summarize_rag(None)

        self.assertEqual(
            metrics["status"],
            "not_completed"
        )

        self.assertIsNone(
            metrics["retrieval_requests"]
        )


if __name__ == "__main__":

    unittest.main()
