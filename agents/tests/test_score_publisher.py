import asyncio
import json
import unittest

from unittest.mock import patch

import httpx

from agents.evaluation.runner import EvaluationRun

from agents.evaluation.publisher_settings import (
    PublisherSettings,
)

from agents.evaluation.score_publisher import (
    ScorePublisher,
)

from agents.tests.test_evaluation_aggregation import (
    build_run,
)


TRACE_ID = "1234567890abcdef1234567890abcdef"

SECRET = "sk-lf-synthetic-test"


def make_settings(**overrides):

    values = {
        "enabled": True,
        "project_id": "synthetic-project",
        "secret_key": SECRET,
        "timeout_seconds": 2,
    }

    values.update(overrides)

    return PublisherSettings(**values)


def make_run(trace_id=TRACE_ID):

    run = build_run()

    metrics = run.evaluation.metrics.model_copy(
        update={"trace_id": trace_id}
    )

    evaluation = run.evaluation.model_copy(
        update={"metrics": metrics}
    )

    return EvaluationRun(
        evaluation=evaluation,
        semantic=run.semantic,
    )


class TestPublisherSettings(unittest.TestCase):

    def test_valid_settings(self):

        settings = make_settings()

        self.assertTrue(settings.enabled)

    def test_disabled_without_credentials(self):

        settings = make_settings(
            enabled=False,
            project_id="",
            secret_key="",
        )

        self.assertFalse(settings.enabled)

    def test_missing_project_id(self):

        with self.assertRaises(ValueError):

            make_settings(project_id="")

    def test_invalid_project_id(self):

        with self.assertRaises(ValueError):

            make_settings(
                project_id="invalid project"
            )

    def test_missing_secret_key(self):

        with self.assertRaises(ValueError):

            make_settings(secret_key="")

    def test_invalid_secret_key(self):

        with self.assertRaises(ValueError):

            make_settings(secret_key="invalid")

    def test_invalid_timeout(self):

        for timeout in (0, 31, -1, True, 1.5):

            with self.subTest(timeout=timeout):

                with self.assertRaises(ValueError):

                    make_settings(
                        timeout_seconds=timeout
                    )

    def test_invalid_enabled_type(self):

        with self.assertRaises(ValueError):

            make_settings(enabled="true")

    def test_secret_hidden_from_repr(self):

        self.assertNotIn(
            SECRET,
            repr(make_settings()),
        )

    def test_fixed_https_endpoint(self):

        self.assertEqual(
            make_settings().endpoint,
            "https://cloud.langfuse.com"
            "/api/public/scores",
        )


class TestScorePublisher(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):

        self.captured = []

        self.run = make_run()

    def publisher(
        self,
        status=200,
        settings=None,
    ):

        def handler(request):

            self.captured.append(request)

            return httpx.Response(status)

        return ScorePublisher(
            settings or make_settings(),
            transport=httpx.MockTransport(
                handler
            ),
        )

    async def test_successful_publication(self):

        result = await self.publisher().publish(
            self.run
        )

        self.assertEqual(
            result.status,
            "accepted",
        )

        self.assertEqual(result.requests, 1)

        self.assertGreater(
            result.score_count,
            0,
        )

    async def test_batch_request(self):

        result = await self.publisher().publish(
            self.run
        )

        self.assertEqual(
            len(self.captured),
            1,
        )

        payload = json.loads(
            self.captured[0].content
        )

        self.assertEqual(
            len(payload),
            result.score_count,
        )

    async def test_authentication_headers(self):

        await self.publisher().publish(self.run)

        request = self.captured[0]

        self.assertEqual(
            request.headers["authorization"],
            f"Bearer {SECRET}",
        )

        self.assertEqual(
            request.headers["langfuse-project-id"],
            "synthetic-project",
        )

    async def test_trace_association(self):

        await self.publisher().publish(self.run)

        payload = json.loads(
            self.captured[0].content
        )

        self.assertTrue(payload)

        for score in payload:

            self.assertEqual(
                score["traceId"],
                TRACE_ID,
            )

    async def test_payload_allowlist(self):

        await self.publisher().publish(self.run)

        payload = json.loads(
            self.captured[0].content
        )

        expected = {
            "id",
            "traceId",
            "name",
            "value",
            "dataType",
        }

        for score in payload:

            self.assertEqual(
                set(score),
                expected,
            )

            self.assertEqual(
                score["dataType"],
                "NUMERIC",
            )

            self.assertNotIn(
                SECRET,
                json.dumps(score),
            )

    async def test_disabled_publisher(self):

        publisher = self.publisher(
            settings=make_settings(
                enabled=False,
            )
        )

        result = await publisher.publish(
            self.run
        )

        self.assertEqual(
            result.status,
            "disabled",
        )

        self.assertEqual(result.requests, 0)

        self.assertEqual(self.captured, [])

    async def test_missing_trace_id(self):

        result = await self.publisher().publish(
            make_run(trace_id=None)
        )

        self.assertEqual(
            result.status,
            "skipped",
        )

        self.assertEqual(result.requests, 0)

        self.assertEqual(self.captured, [])

    async def test_invalid_trace_id(self):

        result = await self.publisher().publish(
            make_run(trace_id="invalid")
        )

        self.assertEqual(
            result.status,
            "skipped",
        )

        self.assertEqual(self.captured, [])

    async def test_zero_trace_id(self):

        result = await self.publisher().publish(
            make_run(trace_id="0" * 32)
        )

        self.assertEqual(
            result.status,
            "skipped",
        )

        self.assertEqual(self.captured, [])

    async def test_invalid_configuration(self):

        publisher = ScorePublisher()

        with patch(
            "agents.evaluation.score_publisher.PublisherSettings",
            side_effect=ValueError(
                "Synthetic configuration failure"
            ),
        ):

            result = await publisher.publish(
                self.run
            )

        self.assertEqual(
            result.error_code,
            "PUBLISH_CONFIG_INVALID",
        )

        self.assertEqual(result.requests, 0)

    async def test_payload_failure(self):

        with patch(
            "agents.evaluation.score_publisher.build_score_payload",
            side_effect=ValueError(
                "Synthetic payload failure"
            ),
        ):

            result = await self.publisher().publish(
                self.run
            )

        self.assertEqual(
            result.error_code,
            "PUBLISH_PAYLOAD_INVALID",
        )

        self.assertEqual(result.requests, 0)

    async def test_score_limit(self):

        with patch(
            "agents.evaluation.score_publisher.build_score_payload",
            return_value=[{} for _ in range(33)],
        ):

            result = await self.publisher().publish(
                self.run
            )

        self.assertEqual(
            result.error_code,
            "PUBLISH_SCORE_LIMIT",
        )

        self.assertEqual(result.requests, 0)

    async def test_http_401(self):

        result = await self.publisher(401).publish(
            self.run
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_ACCESS_DENIED",
        )

    async def test_http_403(self):

        result = await self.publisher(403).publish(
            self.run
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_ACCESS_DENIED",
        )

    async def test_http_400(self):

        result = await self.publisher(400).publish(
            self.run
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_REQUEST_REJECTED",
        )

    async def test_http_429(self):

        result = await self.publisher(429).publish(
            self.run
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_RATE_LIMITED",
        )

        self.assertEqual(result.requests, 1)

        self.assertEqual(len(self.captured), 1)

    async def test_http_503(self):

        result = await self.publisher(503).publish(
            self.run
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_PROVIDER_UNAVAILABLE",
        )

        self.assertEqual(result.requests, 1)

        self.assertEqual(len(self.captured), 1)

    async def test_redirect_not_followed(self):

        def handler(request):

            self.captured.append(request)

            return httpx.Response(
                307,
                headers={
                    "Location":
                        "https://example.com"
                },
            )

        publisher = ScorePublisher(
            make_settings(),
            transport=httpx.MockTransport(
                handler
            ),
        )

        result = await publisher.publish(
            self.run
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_REDIRECT_REJECTED",
        )

        self.assertEqual(len(self.captured), 1)

    async def test_network_failure(self):

        def handler(request):

            raise httpx.ConnectError(
                "Synthetic connection failure",
                request=request,
            )

        publisher = ScorePublisher(
            make_settings(),
            transport=httpx.MockTransport(
                handler
            ),
        )

        result = await publisher.publish(
            self.run
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_NETWORK_ERROR",
        )

        self.assertEqual(result.requests, 1)

    async def test_http_timeout(self):

        def handler(request):

            raise httpx.ReadTimeout(
                "Synthetic timeout",
                request=request,
            )

        publisher = ScorePublisher(
            make_settings(),
            transport=httpx.MockTransport(
                handler
            ),
        )

        result = await publisher.publish(
            self.run
        )

        self.assertEqual(
            result.status,
            "timeout",
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_TIMEOUT",
        )

    async def test_overall_timeout(self):

        async def handler(request):

            await asyncio.sleep(5)

            return httpx.Response(200)

        publisher = ScorePublisher(
            make_settings(
                timeout_seconds=1
            ),
            transport=httpx.MockTransport(
                handler
            ),
        )

        result = await publisher.publish(
            self.run
        )

        self.assertEqual(
            result.status,
            "timeout",
        )

    async def test_cancellation_propagates(self):

        async def handler(request):

            raise asyncio.CancelledError()

        publisher = ScorePublisher(
            make_settings(),
            transport=httpx.MockTransport(
                handler
            ),
        )

        with self.assertRaises(
            asyncio.CancelledError
        ):

            await publisher.publish(self.run)

    async def test_sensitive_error_not_returned(self):

        def handler(request):

            raise RuntimeError(
                f"Synthetic error: {SECRET}"
            )

        publisher = ScorePublisher(
            make_settings(),
            transport=httpx.MockTransport(
                handler
            ),
        )

        result = await publisher.publish(
            self.run
        )

        self.assertEqual(
            result.error_code,
            "PUBLISH_EXECUTION_FAILED",
        )

        self.assertNotIn(
            SECRET,
            repr(result),
        )

    async def test_response_body_not_exposed(self):

        def handler(request):

            return httpx.Response(
                400,
                text=f"Synthetic error: {SECRET}",
            )

        publisher = ScorePublisher(
            make_settings(),
            transport=httpx.MockTransport(
                handler
            ),
        )

        result = await publisher.publish(
            self.run
        )

        self.assertNotIn(
            SECRET,
            repr(result),
        )

    async def test_evaluation_not_modified(self):

        original = self.run.to_artifact()

        await self.publisher().publish(self.run)

        self.assertEqual(
            self.run.to_artifact(),
            original,
        )


if __name__ == "__main__":
    unittest.main()
