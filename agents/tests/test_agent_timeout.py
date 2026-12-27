import asyncio
import unittest

from unittest.mock import patch

from agents.budget import InvestigationBudget
from agents.configuration.agent_settings import AgentSettings
from agents.tests import test_agent_tool_execution as tools


async def slow_operation(*args, **kwargs):
    await asyncio.sleep(10)


class TestAgentTimeout(
    tools.TestAgentToolExecution
):

    def short_budget(self):

        return InvestigationBudget(
            limits=AgentSettings(
                max_llm_requests=8,
                max_tool_calls=12,
                max_total_tokens=20000,
                max_duration_seconds=0.2
            )
        )

    async def test_llm_timeout(self):

        self.generate_content.side_effect = slow_operation

        with patch(
            "agents.sre_agent.InvestigationBudget",
            side_effect=self.short_budget
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(result["status"], "timeout")
        self.assertIsNone(result["report"])

        self.assertEqual(
            result["metrics"]["llm_requests"], 1
        )

        self.mcp.call_tool.assert_not_awaited()

        self.report_generator.generate.assert_not_awaited()

    async def test_mcp_timeout(self):

        self.generate_content.return_value = (
            tools.make_response([
                ("list_pods", {})
            ])
        )

        self.mcp.call_tool.side_effect = slow_operation

        with patch(
            "agents.sre_agent.InvestigationBudget",
            side_effect=self.short_budget
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(result["status"], "timeout")
        self.assertIsNone(result["report"])

        self.assertEqual(
            result["metrics"]["tool_calls"], 1
        )

        self.assertEqual(len(result["evidence"]), 0)

        self.report_generator.generate.assert_not_awaited()

    async def test_report_generation_timeout(self):

        self.generate_content.side_effect = [
            tools.make_response([
                ("list_pods", {})
            ]),
            tools.make_response([])
        ]

        self.report_generator.generate.side_effect = (
            slow_operation
        )

        with patch(
            "agents.sre_agent.InvestigationBudget",
            side_effect=self.short_budget
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(result["status"], "timeout")
        self.assertIsNone(result["report"])

        self.assertEqual(len(result["evidence"]), 1)

        self.assertEqual(
            result["metrics"]["tool_calls"], 1
        )

        self.report_generator.generate.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
