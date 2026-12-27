import json

from unittest.mock import AsyncMock

from agents.rag_schemas import AgentRAGResult
from agents.rag_service import AgentRAGService
from agents.configuration.rag_settings import AgentRAGSettings

from agents.tests import test_agent_tool_execution as tools
from agents.tests.rag_fixture import make_rag_result


class TestAgentRAGOrchestration(
    tools.TestAgentToolExecution
):

    async def asyncSetUp(self):

        await super().asyncSetUp()

        self.rag = make_rag_result()

    def configure_rag(
        self,
        result,
        failure_mode="continue"
    ):

        service = AgentRAGService(
            settings=AgentRAGSettings(
                enabled=True,
                failure_mode=failure_mode
            )
        )

        service.retrieve_async = AsyncMock(
            return_value=result
        )

        self.agent.rag_service = service

        self.generate_content.side_effect = [
            tools.make_response([
                ("list_pods", {})
            ]),
            tools.make_response([])
        ]

        return service

    async def test_rag_retrieved_once(self):

        service = self.configure_rag(self.rag)

        result = await self.agent.investigate(
            "Investigate OOMKilled"
        )

        service.retrieve_async.assert_awaited_once_with(
            "Investigate OOMKilled"
        )

        self.assertEqual(
            result["metrics"]["rag"]["retrieval_requests"],
            1
        )

        self.assertEqual(
            result["metrics"]["tool_calls"], 1
        )

    async def test_investigation_receives_rag(self):

        self.configure_rag(self.rag)

        await self.agent.investigate(
            "Investigate OOMKilled"
        )

        first_call = (
            self.generate_content.await_args_list[0]
        )

        contents = first_call.kwargs["contents"]

        payload = json.loads(
            contents[0].parts[0].text
        )

        self.assertEqual(
            payload["operational_runbook_knowledge"]["context"],
            self.rag.context.context
        )

    async def test_report_receives_same_context(self):

        self.configure_rag(self.rag)

        await self.agent.investigate(
            "Investigate OOMKilled"
        )

        kwargs = (
            self.report_generator.generate
            .await_args.kwargs
        )

        self.assertIs(
            kwargs["runbook_context"],
            self.rag.context
        )

    async def test_validator_receives_context(self):

        self.configure_rag(self.rag)

        await self.agent.investigate(
            "Investigate OOMKilled"
        )

        kwargs = (
            self.report_generator.parse_response
            .call_args.kwargs
        )

        self.assertIs(
            kwargs["runbook_context"],
            self.rag.context
        )

    async def test_report_budget_includes_context(self):

        self.configure_rag(self.rag)

        await self.agent.investigate(
            "Investigate OOMKilled"
        )

        calls = (
            self.report_generator.build_prompt
            .call_args_list
        )

        self.assertTrue(calls)

        for call in calls:

            self.assertIs(
                call.kwargs["runbook_context"],
                self.rag.context
            )

    async def test_runbooks_not_registered_as_evidence(self):

        self.configure_rag(self.rag)

        result = await self.agent.investigate(
            "Investigate OOMKilled"
        )

        self.assertEqual(
            len(result["evidence"]), 1
        )

        self.assertEqual(
            result["evidence"][0]["id"], "E1"
        )

        self.assertEqual(
            result["metrics"]["rag"][
                "available_runbook_references"
            ],
            1
        )

    async def test_disabled_rag(self):

        self.configure_rag(
            AgentRAGResult(status="disabled")
        )

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(
            result["metrics"]["rag"]["status"],
            "disabled"
        )

        self.assertEqual(
            result["metrics"]["rag"]["embedding_requests"],
            0
        )

        self.assertIsNone(
            self.report_generator.generate
            .await_args.kwargs["runbook_context"]
        )

    async def test_failed_rag_continues(self):

        self.configure_rag(
            AgentRAGResult(
                status="failed",
                retrieval_requests=1,
                error_code="RAG_RETRIEVAL_FAILED",
                limitations=[
                    "Runbook retrieval unavailable."
                ]
            )
        )

        result = await self.agent.investigate(
            "Check application health."
        )

        self.mcp.call_tool.assert_awaited_once()

        self.report_generator.generate.assert_awaited_once()

        self.assertEqual(
            result["metrics"]["rag"]["status"],
            "failed"
        )

        self.assertIsNone(
            result["metrics"]["rag"]["embedding_requests"]
        )

    async def test_timeout_rag_continues(self):

        self.configure_rag(
            AgentRAGResult(
                status="timeout",
                retrieval_requests=1,
                error_code="RAG_TIMEOUT",
                limitations=[
                    "Runbook retrieval timed out."
                ]
            )
        )

        result = await self.agent.investigate(
            "Check application health."
        )

        self.mcp.call_tool.assert_awaited_once()

        self.report_generator.generate.assert_awaited_once()

        self.assertEqual(
            result["metrics"]["rag"]["status"],
            "timeout"
        )

    async def test_required_rag_failure_aborts(self):

        self.configure_rag(
            AgentRAGResult(
                status="failed",
                retrieval_requests=1,
                error_code="RAG_RETRIEVAL_FAILED"
            ),
            failure_mode="abort"
        )

        result = await self.agent.investigate(
            "Investigate OOMKilled"
        )

        self.assertEqual(
            result["status"],
            "rag_unavailable"
        )

        self.assertIsNone(result["report"])

        self.assertEqual(
            result["metrics"]["llm_requests"], 0
        )

        self.generate_content.assert_not_awaited()

        self.mcp.call_tool.assert_not_awaited()

        self.report_generator.generate.assert_not_awaited()
