import unittest

from unittest.mock import AsyncMock

from agents.mcp_client import MCPClient
from agents.tool_validator import ToolArgumentValidator


class TestMCPValidation(unittest.IsolatedAsyncioTestCase):

    def setUp(self):

        self.session = AsyncMock()

        self.client = MCPClient(self.session)

        schema = {
            "type": "object",
            "properties": {
                "pod_name": {
                    "type": "string",
                    "minLength": 1
                }
            },
            "required": ["pod_name"]
        }

        self.client.tools = {
            "get_pod_details": {
                "name": "get_pod_details",
                "description": "Get pod details",
                "input_schema": schema
            }
        }

        self.client.validators = {
            "get_pod_details": ToolArgumentValidator(schema)
        }

    async def test_missing_argument_blocked(self):

        result = await self.client.call_tool(
            "get_pod_details",
            {}
        )

        self.assertFalse(result["success"])
        self.assertIsNone(result["data"])

        self.assertEqual(
            result["error"],
            "Tool arguments failed validation."
        )

        self.session.call_tool.assert_not_awaited()

    async def test_invalid_type_blocked(self):

        result = await self.client.call_tool(
            "get_pod_details",
            {"pod_name": 123}
        )

        self.assertFalse(result["success"])
        self.session.call_tool.assert_not_awaited()

    async def test_unknown_argument_blocked(self):

        result = await self.client.call_tool(
            "get_pod_details",
            {
                "pod_name": "postgres-0",
                "namespace": "kube-system"
            }
        )

        self.assertFalse(result["success"])
        self.session.call_tool.assert_not_awaited()

    async def test_unauthorized_tool_blocked(self):

        with self.assertRaises(ValueError):

            await self.client.call_tool(
                "delete_pod",
                {"pod_name": "postgres-0"}
            )

        self.session.call_tool.assert_not_awaited()

    async def test_valid_arguments_forwarded(self):

        response = self.session.call_tool.return_value

        response.is_error = False

        response.structured_content = {
            "name": "postgres-0",
            "phase": "Running"
        }

        arguments = {"pod_name": "postgres-0"}

        result = await self.client.call_tool(
            "get_pod_details",
            arguments
        )

        self.assertTrue(result["success"])

        self.session.call_tool.assert_awaited_once_with(
            "get_pod_details",
            arguments=arguments,
            read_timeout_seconds=30.0
        )

    async def test_invalid_request_does_not_break_client(self):

        invalid = await self.client.call_tool(
            "get_pod_details",
            {"pod_name": False}
        )

        self.assertFalse(invalid["success"])

        response = self.session.call_tool.return_value

        response.is_error = False
        response.structured_content = {"name": "postgres-0"}

        valid = await self.client.call_tool(
            "get_pod_details",
            {"pod_name": "postgres-0"}
        )

        self.assertTrue(valid["success"])
        self.session.call_tool.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
