from copy import deepcopy

from agents.tests import test_agent_tool_execution as tools


class TestEvidenceProjectionIntegration(
    tools.TestAgentToolExecution
):

    async def test_projection_preserves_original_evidence(self):

        data = [
            {
                "name": f"application-{index}",
                "namespace": "devsecops",
                "phase": "Running",
                "node": "kind-worker",
                "containers": [{
                    "name": "application",
                    "ready": True,
                    "restart_count": 0,
                    "reason": "Running",
                    "message": None,
                    "exit_code": None,
                    "last_termination": None,
                }],
            }
            for index in range(10)
        ]

        original = deepcopy(data)

        self.mcp.call_tool.return_value = {
            "tool": "list_pods",
            "success": True,
            "data": data,
            "error": None,
            "latency_ms": 1.0,
        }

        first_response = tools.make_response([
            ("list_pods", {})
        ])

        first_response.function_calls[0].id = (
            "test-call-1"
        )

        self.generate_content.side_effect = [
            first_response,
            tools.make_response([]),
        ]

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(
            result["status"],
            "completed",
        )

        self.assertEqual(
            result["evidence"][0]["data"],
            original,
        )

        self.assertEqual(data, original)

        second_request = (
            self.generate_content.await_args_list[1]
        )

        history = second_request.kwargs["contents"]

        responses = [
            part.function_response
            for content in history
            for part in content.parts
            if part.function_response is not None
        ]

        self.assertEqual(len(responses), 1)

        response = responses[0]

        self.assertEqual(
            response.id,
            "test-call-1",
        )

        self.assertEqual(
            response.name,
            "list_pods",
        )

        payload = response.response

        self.assertEqual(
            payload["evidence_id"],
            "E1",
        )

        self.assertNotIn("latency_ms", payload)
        self.assertNotIn("tool", payload)
        self.assertNotIn("error", payload)

        self.assertIn(
            "evidence_projection",
            payload,
        )

        self.assertEqual(
            len(payload["data"]),
            len(original),
        )

        container = (
            payload["data"][0]["containers"][0]
        )

        self.assertNotIn("message", container)
        self.assertNotIn("exit_code", container)
        self.assertNotIn("last_termination", container)

        self.assertIs(container["ready"], True)

        report_arguments = (
            self.report_generator.generate
            .await_args.kwargs
        )

        self.assertEqual(
            report_arguments["evidence"][0]["data"],
            original,
        )
