import unittest

from copy import deepcopy
from unittest.mock import patch

from agents.mcp_client import ALLOWED_TOOLS

from agents.configuration.agent_settings import (
    AgentSettings,
)

from agents.budget import InvestigationBudget

from agents.tests import (
    test_agent_tool_execution as foundation,
)


class TestAdaptiveToolIntegration(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):

        await foundation.foundation.TestAgentReliability.asyncSetUp(
            self
        )

        self.mcp.call_tool.return_value = {
            "tool": "list_pods",
            "success": True,
            "data": [{
                "name": "postgres-0",
                "phase": "Running",
            }],
            "error": None,
            "latency_ms": 1.0,
        }

        self.report_generator.generate.return_value = (
            foundation.make_response([])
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
            "limitations": [],
        }

        self.mcp.tools = {
            name: {
                "name": name,
                "description": f"Diagnostic tool {name}.",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                },
            }
            for name in sorted(ALLOWED_TOOLS)
        }

        self.request_tools = []

    async def investigate(
        self,
        responses,
        *,
        enabled=True,
        incident="Investigate ImagePullBackOff.",
        max_llm_requests=8,
    ):

        pending = iter(responses)

        async def generate(**kwargs):

            config = kwargs["config"]

            names = {
                declaration.name
                for tool in config.tools
                for declaration in tool.function_declarations
            }

            self.request_tools.append(names)

            return next(pending)

        self.generate_content.side_effect = generate

        settings = AgentSettings(
            adaptive_tools_enabled=enabled,
            max_llm_requests=max_llm_requests,
            max_tool_calls=12,
            max_total_tokens=50000,
            max_duration_seconds=180,
        )

        budget = InvestigationBudget(
            limits=settings
        )

        with patch(
            "agents.sre_agent.InvestigationBudget",
            return_value=budget,
        ):

            return await self.agent.investigate(
                incident
            )

    def response(self, calls):

        return foundation.make_response(calls)

    def tool_response(self, reason):

        return {
            "tool": "list_pods",
            "success": True,
            "data": [{
                "name": "application-pod",
                "containers": [{
                    "reason": reason,
                }],
            }],
            "error": None,
            "latency_ms": 1.0,
        }

    def expansion_events(self, result):

        return [
            entry
            for entry in result["trace"]
            if entry.get("type") == "tool_selection"
            and entry.get("stage") == "expansion"
        ]

    async def test_disabled_uses_full_registry(self):

        result = await self.investigate(
            [
                self.response([("list_pods", {})]),
                self.response([]),
            ],
            enabled=False,
        )

        self.assertEqual(
            result["status"],
            "completed",
        )

        self.assertEqual(
            self.request_tools,
            [ALLOWED_TOOLS, ALLOWED_TOOLS],
        )

    async def test_specialized_schema_selection(self):

        self.mcp.call_tool.return_value = (
            self.tool_response("ImagePullBackOff")
        )

        result = await self.investigate([
            self.response([("list_pods", {})]),
            self.response([]),
        ])

        self.assertEqual(result["status"], "completed")

        self.assertEqual(
            len(self.request_tools[0]),
            7,
        )

        self.assertEqual(
            self.request_tools[0],
            self.request_tools[1],
        )

        self.assertEqual(
            self.expansion_events(result),
            [],
        )

    async def test_unexpected_evidence_expands(self):

        self.mcp.call_tool.return_value = (
            self.tool_response("OOMKilled")
        )

        result = await self.investigate([
            self.response([("list_pods", {})]),
            self.response([]),
        ])

        self.assertEqual(
            len(self.request_tools[0]),
            7,
        )

        self.assertEqual(
            self.request_tools[1],
            ALLOWED_TOOLS,
        )

        events = self.expansion_events(result)

        self.assertEqual(len(events), 1)

        self.assertEqual(
            events[0]["reason"],
            "unexpected_diagnostic_symptom",
        )

    async def test_hidden_tool_allowed_next_request(self):

        result = await self.investigate([
            self.response([
                ("get_pod_memory_usage", {}),
            ]),
            self.response([
                ("get_pod_memory_usage", {}),
            ]),
            self.response([]),
        ])

        self.mcp.call_tool.assert_awaited_once_with(
            "get_pod_memory_usage",
            {},
        )

        self.assertNotIn(
            "get_pod_memory_usage",
            self.request_tools[0],
        )

        self.assertIn(
            "get_pod_memory_usage",
            self.request_tools[1],
        )

        self.assertEqual(
            result["metrics"]["tool_calls"],
            1,
        )

    async def test_hidden_tools_blocked_same_batch(self):

        await self.investigate([
            self.response([
                ("get_pod_memory_usage", {}),
                ("get_pod_cpu_usage", {}),
            ]),
            self.response([
                ("list_pods", {}),
            ]),
            self.response([]),
        ])

        self.mcp.call_tool.assert_awaited_once_with(
            "list_pods",
            {},
        )

    async def test_unauthorized_tool_remains_blocked(self):

        result = await self.investigate([
            self.response([
                ("delete_namespace", {}),
            ]),
            self.response([
                ("list_pods", {}),
            ]),
            self.response([]),
        ])

        self.mcp.call_tool.assert_awaited_once_with(
            "list_pods",
            {},
        )

        self.assertEqual(
            self.expansion_events(result),
            [],
        )

    async def test_no_evidence_expands_once(self):

        result = await self.investigate([
            self.response([]),
            self.response([
                ("list_pods", {}),
            ]),
            self.response([]),
        ])

        self.assertEqual(
            len(self.request_tools[0]),
            7,
        )

        self.assertEqual(
            self.request_tools[1],
            ALLOWED_TOOLS,
        )

        events = self.expansion_events(result)

        self.assertEqual(len(events), 1)

        self.assertEqual(
            events[0]["reason"],
            "no_evidence_fallback",
        )

    async def test_expansion_respects_request_budget(self):

        result = await self.investigate(
            [self.response([])],
            max_llm_requests=2,
        )

        self.assertEqual(
            len(self.request_tools),
            1,
        )

        self.assertEqual(
            result["metrics"]["llm_requests"],
            2,
        )

        self.mcp.call_tool.assert_not_awaited()

    async def test_unknown_incident_uses_full_registry(self):

        await self.investigate(
            [
                self.response([("list_pods", {})]),
                self.response([]),
            ],
            incident="Investigate application problems.",
        )

        self.assertEqual(
            self.request_tools[0],
            ALLOWED_TOOLS,
        )

    async def test_context_accounts_for_expanded_schemas(self):

        self.mcp.call_tool.return_value = (
            self.tool_response("OOMKilled")
        )

        result = await self.investigate([
            self.response([("list_pods", {})]),
            self.response([]),
        ])

        checks = [
            entry
            for entry in result["trace"]
            if entry.get("type") == "budget_check"
            and entry.get("stage") == "investigation"
        ]

        self.assertEqual(len(checks), 2)

        first = checks[0]["context_accounting"]
        second = checks[1]["context_accounting"]

        self.assertGreater(
            second["component_bytes"]["tools"],
            first["component_bytes"]["tools"],
        )

        self.assertEqual(
            checks[0]["tool_selection"][
                "selected_tool_count"
            ],
            7,
        )

        self.assertEqual(
            checks[1]["tool_selection"][
                "selected_tool_count"
            ],
            16,
        )

    async def test_original_registry_preserved(self):

        original = deepcopy(self.mcp.tools)

        await self.investigate([
            self.response([("list_pods", {})]),
            self.response([]),
        ])

        self.assertEqual(
            self.mcp.tools,
            original,
        )


if __name__ == "__main__":

    unittest.main()
