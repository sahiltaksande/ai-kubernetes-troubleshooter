import unittest

from types import SimpleNamespace

from agents.tests import test_agent_tool_execution as tools


class TestMalformedArguments(
    tools.TestAgentToolExecution
):

    async def check_malformed(self, arguments):

        response = tools.make_response([
            ("list_pods", {})
        ])

        response.function_calls = [
            SimpleNamespace(
                name="list_pods",
                args=arguments,
                id=None
            )
        ]

        self.generate_content.side_effect = [
            response,
            tools.make_response([])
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

        self.report_generator.generate.assert_awaited_once()

    async def test_list_arguments(self):
        await self.check_malformed([])

    async def test_string_arguments(self):
        await self.check_malformed("invalid")

    async def test_integer_arguments(self):
        await self.check_malformed(123)

    async def test_boolean_arguments(self):
        await self.check_malformed(False)

    async def test_dictionary_convertible_list(self):
        await self.check_malformed([
            ["namespace", "kube-system"]
        ])

    async def test_non_serializable_arguments(self):
        await self.check_malformed({
            "value": object()
        })

    async def test_nan_arguments(self):
        await self.check_malformed({
            "value": float("nan")
        })


if __name__ == "__main__":
    unittest.main()
