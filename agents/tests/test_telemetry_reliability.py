import asyncio
import unittest

from types import SimpleNamespace
from unittest.mock import Mock, patch

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.trace import StatusCode

from agents.observability.instrumentation import (
    safe_span,
    set_attributes,
    mark_success,
    mark_error,
    record_investigation_result,
    record_llm_response,
    record_mcp_result,
    llm_span,
    mcp_span,
)


class TestTelemetryReliability(unittest.IsolatedAsyncioTestCase):

    def setUp(self):

        self.exporter = InMemorySpanExporter()

        self.provider = TracerProvider(
            shutdown_on_exit=False
        )

        self.provider.add_span_processor(
            SimpleSpanProcessor(self.exporter)
        )

        self.tracer = self.provider.get_tracer(
            "test-sre-reliability"
        )

        self.tracer_patch = patch(
            "agents.observability.instrumentation.get_tracer",
            return_value=self.tracer,
        )

        self.tracer_patch.start()

        self.addCleanup(self.provider.shutdown)
        self.addCleanup(self.tracer_patch.stop)

    def get_spans(self):

        return self.exporter.get_finished_spans()

    def test_initialization_failure_isolated(self):

        with patch(
            "agents.observability.instrumentation.get_tracer",
            side_effect=RuntimeError("Exporter unavailable"),
        ):

            with safe_span("test.failure") as span:

                self.assertIsNone(span)

                result = 10 + 20

        self.assertEqual(result, 30)
        self.assertEqual(len(self.get_spans()), 0)

    def test_span_creation_failure_isolated(self):

        tracer = Mock()

        tracer.start_as_current_span.side_effect = (
            RuntimeError("Span creation failed")
        )

        with patch(
            "agents.observability.instrumentation.get_tracer",
            return_value=tracer,
        ):

            with safe_span("test.failure") as span:

                self.assertIsNone(span)

                result = "operation completed"

        self.assertEqual(
            result,
            "operation completed"
        )

    def test_span_exit_failure_isolated(self):

        tracer = Mock()
        manager = Mock()

        manager.__enter__ = Mock(
            return_value=Mock()
        )

        manager.__exit__ = Mock(
            side_effect=RuntimeError("Export failed")
        )

        tracer.start_as_current_span.return_value = (
            manager
        )

        with patch(
            "agents.observability.instrumentation.get_tracer",
            return_value=tracer,
        ):

            with safe_span("test.exit"):

                result = "completed"

        self.assertEqual(result, "completed")

    def test_attribute_failure_isolated(self):

        span = Mock()

        span.set_attribute.side_effect = (
            RuntimeError("Attribute recording failed")
        )

        set_attributes(
            span,
            {"sre.test.count": 1}
        )

    def test_status_failure_isolated(self):

        span = Mock()

        span.set_status.side_effect = (
            RuntimeError("Status recording failed")
        )

        mark_success(span)
        mark_error(span, "test_failure")

    def test_original_exception_preserved(self):

        original = RuntimeError(
            "SENSITIVE_EXCEPTION_CONTENT"
        )

        with self.assertRaises(RuntimeError) as caught:

            with safe_span("test.exception"):

                raise original

        self.assertIs(caught.exception, original)

        spans = self.get_spans()

        self.assertEqual(len(spans), 1)

        self.assertEqual(
            spans[0].status.status_code,
            StatusCode.ERROR
        )

        self.assertEqual(
            spans[0].attributes["sre.error.category"],
            "execution_failed"
        )

        self.assertNotIn(
            "SENSITIVE_EXCEPTION_CONTENT",
            spans[0].to_json()
        )

        self.assertEqual(len(spans[0].events), 0)

    async def test_cancellation_propagates(self):

        started = asyncio.Event()

        async def operation():

            with safe_span("test.cancelled"):

                started.set()

                await asyncio.sleep(60)

        task = asyncio.create_task(operation())

        await started.wait()

        task.cancel()

        with self.assertRaises(asyncio.CancelledError):

            await task

        spans = self.get_spans()

        self.assertEqual(len(spans), 1)

        self.assertEqual(
            spans[0].status.status_code,
            StatusCode.ERROR
        )

        self.assertEqual(
            spans[0].attributes["sre.error.category"],
            "cancelled"
        )

    async def test_timeout_propagates(self):

        with self.assertRaises(TimeoutError):

            async with asyncio.timeout(0.01):

                with safe_span("test.timeout"):

                    await asyncio.sleep(60)

        spans = self.get_spans()

        self.assertEqual(len(spans), 1)

        self.assertEqual(
            spans[0].status.status_code,
            StatusCode.ERROR
        )

    async def test_concurrent_trace_isolation(self):

        async def investigation(number):

            with safe_span(
                f"investigation.{number}"
            ) as parent:

                await asyncio.sleep(0)

                with safe_span(
                    f"tool.{number}"
                ) as child:

                    await asyncio.sleep(0)

                    self.assertEqual(
                        parent.get_span_context().trace_id,
                        child.get_span_context().trace_id,
                    )

                return parent.get_span_context().trace_id

        trace_ids = await asyncio.gather(
            investigation(1),
            investigation(2),
            investigation(3),
        )

        self.assertEqual(len(set(trace_ids)), 3)

        spans = self.get_spans()

        self.assertEqual(len(spans), 6)

        for number in range(1, 4):

            parent = next(
                span for span in spans
                if span.name == f"investigation.{number}"
            )

            child = next(
                span for span in spans
                if span.name == f"tool.{number}"
            )

            self.assertEqual(
                child.parent.span_id,
                parent.context.span_id,
            )

            self.assertEqual(
                child.context.trace_id,
                parent.context.trace_id,
            )

    def test_investigation_metadata_only(self):

        result = {
            "status": "completed",
            "provider": "gemini",
            "model": "test-model",
            "incident": "SENSITIVE_INCIDENT",
            "report": {
                "summary": "SENSITIVE_REPORT"
            },
            "evidence": [
                {
                    "data": "SENSITIVE_EVIDENCE"
                }
            ],
            "metrics": {
                "llm_requests": 2,
                "tool_calls": 1,
                "input_tokens": 100,
                "output_tokens": 20,
                "total_tokens": 120,
                "rag": {
                    "status": "completed"
                },
            },
        }

        with safe_span("sre.investigation") as span:

            record_investigation_result(
                span,
                result
            )

        exported = self.get_spans()[0]

        self.assertEqual(
            exported.attributes[
                "sre.investigation.total_tokens"
            ],
            120
        )

        self.assertEqual(
            exported.attributes[
                "sre.investigation.evidence_count"
            ],
            1
        )

        serialized = exported.to_json()

        for secret in (
            "SENSITIVE_INCIDENT",
            "SENSITIVE_REPORT",
            "SENSITIVE_EVIDENCE",
        ):

            self.assertNotIn(secret, serialized)

    def test_llm_metadata_only(self):

        response = SimpleNamespace(
            text="SENSITIVE_MODEL_RESPONSE",
            candidates=[
                SimpleNamespace(
                    finish_reason="STOP",
                    content="SENSITIVE_CANDIDATE",
                )
            ],
            function_calls=[
                SimpleNamespace(
                    args={
                        "secret": "SENSITIVE_TOOL_ARGUMENT"
                    }
                )
            ],
            usage_metadata=SimpleNamespace(
                prompt_token_count=100,
                candidates_token_count=25,
                thoughts_token_count=0,
                total_token_count=125,
            ),
        )

        with llm_span(
            "investigation",
            "test-model",
            1
        ) as span:

            record_llm_response(span, response)
            mark_success(span)

        exported = self.get_spans()[0]

        self.assertEqual(
            exported.attributes[
                "gen_ai.usage.input_tokens"
            ],
            100
        )

        self.assertEqual(
            exported.attributes[
                "gen_ai.usage.output_tokens"
            ],
            25
        )

        self.assertEqual(
            exported.attributes[
                "sre.llm.total_tokens"
            ],
            125
        )

        serialized = exported.to_json()

        for secret in (
            "SENSITIVE_MODEL_RESPONSE",
            "SENSITIVE_CANDIDATE",
            "SENSITIVE_TOOL_ARGUMENT",
        ):

            self.assertNotIn(secret, serialized)

    def test_mcp_metadata_only(self):

        result = {
            "success": True,
            "latency_ms": 25.0,
            "evidence_id": "E1",
            "data": {
                "logs": "SENSITIVE_KUBERNETES_LOGS",
                "token": "SENSITIVE_ACCESS_TOKEN",
            },
        }

        with mcp_span(
            "get_pod_logs",
            1
        ) as span:

            record_mcp_result(span, result)

        exported = self.get_spans()[0]

        self.assertTrue(
            exported.attributes[
                "sre.mcp.success"
            ]
        )

        self.assertTrue(
            exported.attributes[
                "sre.mcp.evidence_accepted"
            ]
        )

        serialized = exported.to_json()

        self.assertNotIn(
            "SENSITIVE_KUBERNETES_LOGS",
            serialized
        )

        self.assertNotIn(
            "SENSITIVE_ACCESS_TOKEN",
            serialized
        )

    def test_incomplete_investigation_status(self):

        with safe_span("sre.investigation") as span:

            record_investigation_result(
                span,
                {
                    "status": "incomplete",
                    "metrics": {},
                    "evidence": [],
                    "report": None,
                }
            )

        exported = self.get_spans()[0]

        self.assertEqual(
            exported.status.status_code,
            StatusCode.UNSET
        )

    def test_failed_investigation_status(self):

        with safe_span("sre.investigation") as span:

            record_investigation_result(
                span,
                {
                    "status": "failed",
                    "metrics": {},
                    "evidence": [],
                    "report": None,
                }
            )

        exported = self.get_spans()[0]

        self.assertEqual(
            exported.status.status_code,
            StatusCode.ERROR
        )

    def test_failed_mcp_status(self):

        with mcp_span("list_pods", 1) as span:

            record_mcp_result(
                span,
                {
                    "success": False,
                    "error": "SENSITIVE_ERROR_DETAILS",
                    "latency_ms": 10.0,
                }
            )

        exported = self.get_spans()[0]

        self.assertEqual(
            exported.status.status_code,
            StatusCode.ERROR
        )

        self.assertFalse(
            exported.attributes[
                "sre.mcp.success"
            ]
        )

        self.assertNotIn(
            "SENSITIVE_ERROR_DETAILS",
            exported.to_json()
        )


if __name__ == "__main__":
    unittest.main()
