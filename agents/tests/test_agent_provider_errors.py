import unittest

from google.genai.errors import ClientError, ServerError

from agents.tests import test_agent_reliability as foundation


class TestAgentProviderErrors(
    foundation.TestAgentReliability
):

    async def check_provider_error(
        self,
        error,
        expected_status
    ):

        self.generate_content.side_effect = error

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(
            result["status"],
            expected_status
        )

        self.assertIsNone(result["report"])

        self.assertEqual(
            result["metrics"]["llm_requests"],
            1
        )

        self.mcp.call_tool.assert_not_awaited()

        self.report_generator.generate.assert_not_awaited()

        self.assertNotIn(
            "SYNTHETIC_PRIVATE_DETAILS",
            str(result)
        )

    async def test_rate_limit(self):

        await self.check_provider_error(
            ClientError(
                429,
                {"error": {
                    "code": 429,
                    "message": "SYNTHETIC_PRIVATE_DETAILS"
                }}
            ),
            "rate_limited"
        )

    async def test_access_denied(self):

        await self.check_provider_error(
            ClientError(
                403,
                {"error": {
                    "code": 403,
                    "message": "SYNTHETIC_PRIVATE_DETAILS"
                }}
            ),
            "provider_access_denied"
        )

    async def test_invalid_request(self):

        await self.check_provider_error(
            ClientError(
                400,
                {"error": {
                    "code": 400,
                    "message": "SYNTHETIC_PRIVATE_DETAILS"
                }}
            ),
            "provider_request_failed"
        )

    async def test_provider_unavailable(self):

        await self.check_provider_error(
            ServerError(
                503,
                {"error": {
                    "code": 503,
                    "message": "SYNTHETIC_PRIVATE_DETAILS"
                }}
            ),
            "provider_unavailable"
        )

    async def test_grouped_provider_error(self):

        error = ClientError(
            429,
            {"error": {
                "code": 429,
                "message": "SYNTHETIC_PRIVATE_DETAILS"
            }}
        )

        await self.check_provider_error(
            ExceptionGroup(
                "Synthetic exception group.",
                [error]
            ),
            "rate_limited"
        )


if __name__ == "__main__":
    unittest.main()
