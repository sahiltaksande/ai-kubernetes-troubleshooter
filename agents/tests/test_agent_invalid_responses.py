import unittest

from agents.report_validator import ReportValidationError
from agents.tests import test_agent_tool_execution as tools


class TestAgentInvalidResponses(
    tools.TestAgentToolExecution
):

    async def test_missing_token_metadata(self):

        response = tools.make_response([
            ("list_pods", {})
        ])

        response.usage_metadata = None

        self.generate_content.return_value = response

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["report"])

        self.mcp.call_tool.assert_not_awaited()
        self.report_generator.generate.assert_not_awaited()

    async def test_missing_total_token_count(self):

        response = tools.make_response([
            ("list_pods", {})
        ])

        response.usage_metadata.total_token_count = None

        self.generate_content.return_value = response

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "failed")
        self.assertIsNone(result["report"])

        self.mcp.call_tool.assert_not_awaited()
        self.report_generator.generate.assert_not_awaited()

    async def test_diagnostic_response_truncated(self):

        response = tools.make_response([])

        response.candidates[0].finish_reason = "MAX_TOKENS"

        self.generate_content.return_value = response

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "incomplete")

        self.mcp.call_tool.assert_not_awaited()
        self.report_generator.generate.assert_awaited_once()

    async def test_final_report_truncated(self):

        self.generate_content.side_effect = [
            tools.make_response([
                ("list_pods", {})
            ]),
            tools.make_response([])
        ]

        response = tools.make_response([])

        response.candidates[0].finish_reason = "MAX_TOKENS"

        self.report_generator.generate.return_value = response

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(
            result["status"], "validation_failed"
        )

        self.assertIsNone(result["report"])

        self.assertEqual(len(result["evidence"]), 1)

        self.report_generator.parse_response.assert_not_called()

    async def test_invalid_report_rejected(self):

        self.generate_content.side_effect = [
            tools.make_response([
                ("list_pods", {})
            ]),
            tools.make_response([])
        ]

        self.report_generator.parse_response.side_effect = (
            ReportValidationError(
                "Synthetic invalid evidence reference."
            )
        )

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(
            result["status"], "validation_failed"
        )

        self.assertIsNone(result["report"])

        self.assertEqual(len(result["evidence"]), 1)

        self.assertNotIn(
            "Synthetic invalid evidence reference.",
            str(result)
        )

    async def test_missing_report_usage_metadata(self):

        self.generate_content.side_effect = [
            tools.make_response([
                ("list_pods", {})
            ]),
            tools.make_response([])
        ]

        response = tools.make_response([])
        response.usage_metadata = None

        self.report_generator.generate.return_value = response

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "failed")

        self.assertIsNone(result["report"])

        self.assertEqual(len(result["evidence"]), 1)

        self.report_generator.parse_response.assert_not_called()


if __name__ == "__main__":
    unittest.main()
