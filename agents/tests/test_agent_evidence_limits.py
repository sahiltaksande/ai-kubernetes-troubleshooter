import unittest

from unittest.mock import patch

from agents.evidence import EvidenceRegistry
from agents.tests import test_agent_tool_execution as tools


class TestAgentEvidenceLimits(
    tools.TestAgentToolExecution
):

    async def test_oversized_evidence_rejected(self):

        registry = EvidenceRegistry(
            max_total_bytes=128
        )

        self.mcp.call_tool.return_value = {
            "tool": "list_pods",
            "success": True,
            "data": {
                "message": "x" * 1024
            },
            "error": None,
            "latency_ms": 1.0
        }

        self.generate_content.return_value = (
            tools.make_response([
                ("list_pods", {})
            ])
        )

        with patch(
            "agents.sre_agent.EvidenceRegistry",
            return_value=registry
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(result["status"], "incomplete")

        self.assertEqual(len(result["evidence"]), 0)

        self.assertEqual(
            result["investigation_end"],
            "Evidence storage limit reached."
        )

        self.generate_content.assert_awaited_once()

        self.report_generator.generate.assert_awaited_once()

    async def test_existing_evidence_preserved(self):

        registry = EvidenceRegistry(
            max_total_bytes=1024
        )

        self.mcp.tools["list_deployments"] = {
            "name": "list_deployments",
            "description": "List deployments.",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        }

        self.mcp.call_tool.side_effect = [
            {
                "tool": "list_pods",
                "success": True,
                "data": {"name": "postgres-0"},
                "error": None,
                "latency_ms": 1.0
            },
            {
                "tool": "list_deployments",
                "success": True,
                "data": {"message": "x" * 2048},
                "error": None,
                "latency_ms": 1.0
            }
        ]

        self.generate_content.return_value = (
            tools.make_response([
                ("list_pods", {}),
                ("list_deployments", {})
            ])
        )

        with patch(
            "agents.sre_agent.EvidenceRegistry",
            return_value=registry
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(result["status"], "incomplete")

        self.assertEqual(len(result["evidence"]), 1)

        self.assertEqual(
            result["evidence"][0]["id"], "E1"
        )

        self.assertEqual(
            result["metrics"]["tool_calls"], 2
        )

        self.assertLessEqual(
            result["evidence_summary"]["total_bytes"],
            1024
        )

        self.report_generator.generate.assert_awaited_once()

    async def test_remaining_calls_blocked_after_limit(self):

        registry = EvidenceRegistry(
            max_total_bytes=128
        )

        self.mcp.tools["list_deployments"] = {
            "name": "list_deployments",
            "description": "List deployments.",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        }

        self.mcp.call_tool.return_value = {
            "tool": "list_pods",
            "success": True,
            "data": {"message": "x" * 1024},
            "error": None,
            "latency_ms": 1.0
        }

        self.generate_content.return_value = (
            tools.make_response([
                ("list_pods", {}),
                ("list_deployments", {})
            ])
        )

        with patch(
            "agents.sre_agent.EvidenceRegistry",
            return_value=registry
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(result["status"], "incomplete")

        self.mcp.call_tool.assert_awaited_once_with(
            "list_pods", {}
        )

        self.assertEqual(
            result["metrics"]["tool_calls"], 1
        )

        self.assertEqual(len(result["evidence"]), 0)

        self.report_generator.generate.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
