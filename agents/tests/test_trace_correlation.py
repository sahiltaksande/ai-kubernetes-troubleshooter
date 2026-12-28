import asyncio
import unittest

from contextlib import contextmanager
from unittest.mock import AsyncMock, patch

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.sampling import (
    ALWAYS_ON,
    ALWAYS_OFF,
)

from agents.sre_agent import SREAgent
from agents.evaluation.runner import (
    extract_execution_metrics,
)


class TestTraceCorrelation(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):

        self.provider = TracerProvider(
            sampler=ALWAYS_ON,
            shutdown_on_exit=False,
        )

        self.tracer = self.provider.get_tracer(
            "trace-correlation-tests"
        )

        self.addCleanup(self.provider.shutdown)

        self.agent = SREAgent.__new__(SREAgent)

        self.agent._investigate = AsyncMock(
            side_effect=lambda incident: {
                "status": "completed",
                "evidence": [],
                "trace": [],
                "metrics": {
                    "llm_requests": 0,
                    "tool_calls": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "thinking_tokens": 0,
                    "total_tokens": 0,
                    "elapsed_seconds": 0.1,
                },
            }
        )

        self.captured_ids = []

    @contextmanager
    def sampled_span(self, name):

        with self.tracer.start_as_current_span(
            name
        ) as span:

            self.captured_ids.append(
                format(
                    span.get_span_context().trace_id,
                    "032x",
                )
            )

            yield span

    @contextmanager
    def unavailable_span(self, name):

        yield None

    async def investigate(self, span_factory):

        with patch(
            "agents.sre_agent.safe_span",
            span_factory,
        ), patch(
            "agents.sre_agent.record_investigation_result"
        ):

            return await self.agent.investigate(
                "Synthetic investigation"
            )

    async def test_agent_returns_trace_id(self):

        result = await self.investigate(
            self.sampled_span
        )

        self.assertEqual(
            result["trace_id"],
            self.captured_ids[0],
        )

    async def test_evaluation_preserves_trace_id(self):

        result = await self.investigate(
            self.sampled_span
        )

        metrics = extract_execution_metrics(result)

        self.assertEqual(
            metrics.trace_id,
            self.captured_ids[0],
        )

    async def test_unavailable_telemetry(self):

        result = await self.investigate(
            self.unavailable_span
        )

        self.assertIsNone(result["trace_id"])

        self.assertEqual(
            result["status"],
            "completed",
        )

    async def test_missing_trace_id_in_evaluation(self):

        result = await self.investigate(
            self.unavailable_span
        )

        metrics = extract_execution_metrics(result)

        self.assertIsNone(metrics.trace_id)

    async def test_unsampled_investigation(self):

        provider = TracerProvider(
            sampler=ALWAYS_OFF,
            shutdown_on_exit=False,
        )

        self.addCleanup(provider.shutdown)

        tracer = provider.get_tracer(
            "unsampled-correlation-tests"
        )

        @contextmanager
        def unsampled_span(name):

            with tracer.start_as_current_span(
                name
            ) as span:

                yield span

        result = await self.investigate(
            unsampled_span
        )

        self.assertIsNone(result["trace_id"])

    async def test_independent_investigations(self):

        first = await self.investigate(
            self.sampled_span
        )

        second = await self.investigate(
            self.sampled_span
        )

        self.assertIsNotNone(first["trace_id"])
        self.assertIsNotNone(second["trace_id"])

        self.assertNotEqual(
            first["trace_id"],
            second["trace_id"],
        )

    async def test_concurrent_investigations(self):

        async def simulated_investigation(incident):

            await asyncio.sleep(0)

            return {
                "status": "completed",
                "trace": [],
                "incident": incident,
            }

        self.agent._investigate.side_effect = (
            simulated_investigation
        )

        with patch(
            "agents.sre_agent.safe_span",
            self.sampled_span,
        ), patch(
            "agents.sre_agent.record_investigation_result"
        ):

            first, second = await asyncio.gather(
                self.agent.investigate("Incident A"),
                self.agent.investigate("Incident B"),
            )

        self.assertEqual(
            first["trace_id"],
            self.captured_ids[0],
        )

        self.assertEqual(
            second["trace_id"],
            self.captured_ids[1],
        )

        self.assertNotEqual(
            first["trace_id"],
            second["trace_id"],
        )

    async def test_existing_trace_list_preserved(self):

        result = await self.investigate(
            self.sampled_span
        )

        self.assertEqual(result["trace"], [])

        self.assertIsNotNone(
            result["trace_id"]
        )

    async def test_investigation_error_propagates(self):

        self.agent._investigate.side_effect = (
            RuntimeError("Synthetic failure")
        )

        with self.assertRaises(RuntimeError):

            await self.investigate(
                self.sampled_span
            )

    async def test_cancellation_propagates(self):

        self.agent._investigate.side_effect = (
            asyncio.CancelledError()
        )

        with self.assertRaises(
            asyncio.CancelledError
        ):

            await self.investigate(
                self.sampled_span
            )


if __name__ == "__main__":
    unittest.main()
