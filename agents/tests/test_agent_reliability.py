import unittest

from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from agents.sre_agent import SREAgent
from agents.rag_service import AgentRAGService
from agents.configuration.rag_settings import AgentRAGSettings


class TestAgentReliability(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):

        self.mcp = MagicMock()

        self.mcp.tools = {
            "list_pods": {
                "name": "list_pods",
                "description": "List application pods.",
                "input_schema": {
                    "type": "object",
                    "properties": {}
                }
            }
        }

        self.mcp.call_tool = AsyncMock()

        self.generate_content = AsyncMock()

        self.provider = MagicMock()

        self.provider.client.aio.models.generate_content = (
            self.generate_content
        )

        self.report_generator = MagicMock()

        self.report_generator.build_prompt.return_value = (
            "Mock report prompt."
        )

        self.report_generator.generate = AsyncMock()

        @asynccontextmanager
        async def mock_connect():
            yield self.mcp

        patches = [
            patch(
                "agents.sre_agent.MCPClient.connect",
                side_effect=mock_connect
            ),
            patch(
                "agents.sre_agent.GeminiProvider",
                return_value=self.provider
            ),
            patch(
                "agents.sre_agent.ReportGenerator",
                return_value=self.report_generator
            )
        ]

        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

        self.agent = SREAgent(
            rag_service=AgentRAGService(
                settings=AgentRAGSettings(enabled=False)
            )
        )

    async def test_empty_incident_rejected(self):

        with self.assertRaises(ValueError):
            await self.agent.investigate("")

        self.generate_content.assert_not_awaited()
        self.mcp.call_tool.assert_not_awaited()

    async def test_oversized_incident_rejected(self):

        with self.assertRaises(ValueError):
            await self.agent.investigate("a" * 4001)

        self.generate_content.assert_not_awaited()
        self.mcp.call_tool.assert_not_awaited()

    async def test_provider_failure_is_controlled(self):

        self.generate_content.side_effect = RuntimeError(
            "Synthetic provider failure."
        )

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["report"])
        self.assertEqual(result["metrics"]["llm_requests"], 1)

        self.mcp.call_tool.assert_not_awaited()
        self.report_generator.generate.assert_not_awaited()

    async def test_missing_usage_metadata(self):

        self.generate_content.return_value = SimpleNamespace(
            usage_metadata=None
        )

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["report"])

        self.mcp.call_tool.assert_not_awaited()
        self.report_generator.generate.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
