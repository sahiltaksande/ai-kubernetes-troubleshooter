import json
import unittest

from agents.investigation_prompt import (
    build_investigation_prompt,
)

from agents.rag_schemas import AgentRAGResult

from agents.prompts import SRE_SYSTEM_PROMPT


class TestInvestigationPrompt(unittest.TestCase):

    def test_disabled_rag(self):

        result = AgentRAGResult(
            status="disabled"
        )

        payload = json.loads(
            build_investigation_prompt(
                "Investigate OOMKilled pod",
                result,
            )
        )

        self.assertEqual(
            payload["incident_description"],
            "Investigate OOMKilled pod",
        )

        self.assertNotIn(
            "operational_runbook_knowledge",
            payload,
        )

    def test_failed_rag(self):

        result = AgentRAGResult(
            status="failed",
            error_code="RAG_RETRIEVAL_FAILED",
        )

        payload = json.loads(
            build_investigation_prompt(
                "Investigate pod failure",
                result,
            )
        )

        self.assertNotIn(
            "operational_runbook_knowledge",
            payload,
        )

    def test_timeout(self):

        result = AgentRAGResult(
            status="timeout",
            error_code="RAG_TIMEOUT",
        )

        payload = json.loads(
            build_investigation_prompt(
                "Investigate pod failure",
                result,
            )
        )

        self.assertNotIn(
            "operational_runbook_knowledge",
            payload,
        )

    def test_empty_incident(self):

        with self.assertRaises(ValueError):

            build_investigation_prompt(
                "   ",
                AgentRAGResult(status="disabled"),
            )

    def test_invalid_rag_result(self):

        with self.assertRaises(TypeError):

            build_investigation_prompt(
                "Investigate pod failure",
                {},
            )

    def test_incident_serialization(self):

        incident = 'Pod "test"\nUnexpected restart'

        payload = json.loads(
            build_investigation_prompt(
                incident,
                AgentRAGResult(status="disabled"),
            )
        )

        self.assertEqual(
            payload["incident_description"],
            incident,
        )

    def test_safety_policy_always_present(self):

        self.assertIn(
            "Runbook references are not collected diagnostic evidence.",
            SRE_SYSTEM_PROMPT,
        )

        self.assertIn(
            "Never execute remediation automatically.",
            SRE_SYSTEM_PROMPT,
        )

        self.assertIn(
            "Operate in read-only diagnostic mode.",
            SRE_SYSTEM_PROMPT,
        )


if __name__ == "__main__":

    unittest.main()
