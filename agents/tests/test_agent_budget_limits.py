import unittest

from unittest.mock import patch

from agents.budget import InvestigationBudget
from agents.configuration.agent_settings import AgentSettings
from agents.tests import test_agent_tool_execution as tools


class TestAgentBudgetLimits(
    tools.TestAgentToolExecution
):

    def make_budget(self, **overrides):

        settings = {
            "max_llm_requests": 8,
            "max_tool_calls": 12,
            "max_total_tokens": 20000,
            "max_duration_seconds": 180
        }

        settings.update(overrides)

        return InvestigationBudget(
            limits=AgentSettings(**settings)
        )

    async def test_insufficient_token_budget(self):

        budget = self.make_budget(
            max_total_tokens=1
        )

        with patch(
            "agents.sre_agent.InvestigationBudget",
            return_value=budget
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(
            result["status"],
            "budget_exhausted"
        )

        self.assertIsNone(result["report"])

        self.generate_content.assert_not_awaited()

        self.report_generator.generate.assert_not_awaited()

        self.mcp.call_tool.assert_not_awaited()

    async def test_actual_token_budget_exceeded(self):

        response = tools.make_response([
            ("list_pods", {})
        ])

        response.usage_metadata.total_token_count = 20001

        self.generate_content.return_value = response

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(
            result["status"],
            "budget_exhausted"
        )

        self.assertEqual(
            result["metrics"]["total_tokens"],
            20001
        )

        self.assertEqual(
            result["metrics"]["remaining_tokens"], 0
        )

        self.mcp.call_tool.assert_not_awaited()

        self.report_generator.generate.assert_not_awaited()

    async def test_llm_budget_preserves_report_request(self):

        budget = self.make_budget(
            max_llm_requests=2
        )

        self.generate_content.return_value = (
            tools.make_response([
                ("list_pods", {})
            ])
        )

        with patch(
            "agents.sre_agent.InvestigationBudget",
            return_value=budget
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(result["status"], "incomplete")

        self.assertEqual(
            result["metrics"]["llm_requests"], 2
        )

        self.assertEqual(
            result["metrics"]["remaining_llm_requests"], 0
        )

        self.generate_content.assert_awaited_once()

        self.report_generator.generate.assert_awaited_once()

        self.assertEqual(len(result["evidence"]), 1)

    async def test_tool_budget_preserves_evidence(self):

        budget = self.make_budget(
            max_tool_calls=1
        )

        self.generate_content.return_value = (
            tools.make_response([
                ("list_pods", {})
            ])
        )

        with patch(
            "agents.sre_agent.InvestigationBudget",
            return_value=budget
        ):

            result = await self.agent.investigate(
                "Check application health."
            )

        self.assertEqual(result["status"], "incomplete")

        self.assertEqual(
            result["metrics"]["tool_calls"], 1
        )

        self.assertEqual(
            result["metrics"]["remaining_tool_calls"], 0
        )

        self.assertEqual(len(result["evidence"]), 1)

        self.generate_content.assert_awaited_once()

        self.report_generator.generate.assert_awaited_once()

    async def test_tool_budget_with_multiple_calls(self):

        budget = self.make_budget(
            max_tool_calls=1
        )

        self.mcp.tools["list_deployments"] = {
            "name": "list_deployments",
            "description": "List deployments.",
            "input_schema": {
                "type": "object",
                "properties": {}
            }
        }

        self.generate_content.return_value = (
            tools.make_response([
                ("list_pods", {}),
                ("list_deployments", {})
            ])
        )

        with patch(
            "agents.sre_agent.InvestigationBudget",
            return_value=budget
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

        self.assertEqual(len(result["evidence"]), 1)


if __name__ == "__main__":
    unittest.main()
