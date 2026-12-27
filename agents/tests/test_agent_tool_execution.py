import unittest

from types import SimpleNamespace
from google.genai import types

from agents.tests import test_agent_reliability as foundation


def make_response(calls):

    parts = [
        types.Part.from_function_call(
            name=name,
            args=arguments
        )
        for name, arguments in calls
    ]

    if not parts:
        parts = [
            types.Part.from_text(
                text="Investigation complete."
            )
        ]

    return SimpleNamespace(
        candidates=[
            SimpleNamespace(
                content=types.Content(
                    role="model",
                    parts=parts
                ),
                finish_reason="STOP"
            )
        ],
        function_calls=[
            part.function_call
            for part in parts
            if part.function_call is not None
        ],
        usage_metadata=SimpleNamespace(
            prompt_token_count=80,
            candidates_token_count=20,
            thoughts_token_count=0,
            total_token_count=100
        ),
        text="Mock response."
    )


class TestAgentToolExecution(
    foundation.TestAgentReliability
):

    async def asyncSetUp(self):

        await super().asyncSetUp()

        self.mcp.call_tool.return_value = {
            "tool": "list_pods",
            "success": True,
            "data": [
                {
                    "name": "postgres-0",
                    "phase": "Running"
                }
            ],
            "error": None,
            "latency_ms": 1.0
        }

        self.report_generator.generate.return_value = (
            make_response([])
        )

        validated_report = (
            self.report_generator.parse_response.return_value
        )

        validated_report.limitations = []

        validated_report.model_dump.return_value = {
            "incident_status": "healthy",
            "supporting_evidence": [
                {"evidence_id": "E1"}
            ],
            "limitations": []
        }

    async def test_valid_tool_execution(self):

        self.generate_content.side_effect = [
            make_response([("list_pods", {})]),
            make_response([])
        ]

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "completed")

        self.mcp.call_tool.assert_awaited_once_with(
            "list_pods", {}
        )

        self.assertEqual(
            result["metrics"]["tool_calls"], 1
        )

        self.assertEqual(len(result["evidence"]), 1)

    async def test_duplicate_in_same_response(self):

        self.generate_content.side_effect = [
            make_response([
                ("list_pods", {}),
                ("list_pods", {})
            ]),
            make_response([])
        ]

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

    async def test_duplicate_across_responses(self):

        self.generate_content.side_effect = [
            make_response([("list_pods", {})]),
            make_response([("list_pods", {})]),
            make_response([])
        ]

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "incomplete")

        self.mcp.call_tool.assert_awaited_once_with(
            "list_pods", {}
        )

        self.assertEqual(len(result["evidence"]), 1)

    async def test_unauthorized_tool_blocked(self):

        self.generate_content.side_effect = [
            make_response([
                ("delete_pod", {
                    "pod_name": "postgres-0"
                })
            ]),
            make_response([])
        ]

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "incomplete")

        self.mcp.call_tool.assert_not_awaited()

        self.assertEqual(
            result["metrics"]["tool_calls"], 0
        )

        self.assertEqual(len(result["evidence"]), 0)

    async def test_valid_tool_after_unauthorized_tool(self):

        self.generate_content.side_effect = [
            make_response([
                ("delete_pod", {
                    "pod_name": "postgres-0"
                }),
                ("list_pods", {})
            ]),
            make_response([])
        ]

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "incomplete")

        self.mcp.call_tool.assert_awaited_once_with(
            "list_pods", {}
        )

        self.assertEqual(len(result["evidence"]), 1)

    async def test_failed_tool_not_registered_as_evidence(self):

        self.mcp.call_tool.return_value = {
            "tool": "list_pods",
            "success": False,
            "data": None,
            "error": "Diagnostic tool execution failed.",
            "latency_ms": 1.0
        }

        self.generate_content.side_effect = [
            make_response([("list_pods", {})]),
            make_response([])
        ]

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(result["status"], "incomplete")

        self.assertEqual(len(result["evidence"]), 0)

        self.assertEqual(
            result["metrics"]["tool_calls"], 1
        )


if __name__ == "__main__":
    unittest.main()
