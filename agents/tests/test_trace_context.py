import re
import unittest

from unittest.mock import Mock

from opentelemetry.trace import (
    INVALID_SPAN,
    NonRecordingSpan,
    SpanContext,
    TraceFlags,
)

from opentelemetry.sdk.trace import TracerProvider

from opentelemetry.sdk.trace.sampling import (
    ALWAYS_ON,
    ALWAYS_OFF,
)

from agents.observability.trace_context import (
    extract_trace_id,
)


class TestTraceContext(unittest.TestCase):

    def setUp(self):

        self.provider = TracerProvider(
            sampler=ALWAYS_ON,
            shutdown_on_exit=False,
        )

        self.tracer = self.provider.get_tracer(
            "trace-context-tests"
        )

        self.addCleanup(
            self.provider.shutdown
        )

    def test_missing_span(self):

        self.assertIsNone(
            extract_trace_id(None)
        )

    def test_invalid_span(self):

        self.assertIsNone(
            extract_trace_id(INVALID_SPAN)
        )

    def test_valid_sampled_span(self):

        with self.tracer.start_as_current_span(
            "investigation"
        ) as span:

            trace_id = extract_trace_id(span)

            self.assertIsNotNone(trace_id)

            self.assertEqual(
                trace_id,
                format(
                    span.get_span_context().trace_id,
                    "032x",
                ),
            )

    def test_trace_id_format(self):

        with self.tracer.start_as_current_span(
            "investigation"
        ) as span:

            trace_id = extract_trace_id(span)

            self.assertIsNotNone(trace_id)

            self.assertIsNotNone(
                re.fullmatch(
                    r"[0-9a-f]{32}",
                    trace_id,
                )
            )

    def test_child_span_shares_trace_id(self):

        with self.tracer.start_as_current_span(
            "investigation"
        ) as parent:

            parent_id = extract_trace_id(parent)

            with self.tracer.start_as_current_span(
                "mcp.tool"
            ) as child:

                child_id = extract_trace_id(child)

                self.assertIsNotNone(parent_id)

                self.assertEqual(
                    parent_id,
                    child_id,
                )

    def test_independent_investigations(self):

        with self.tracer.start_as_current_span(
            "investigation-one"
        ) as first:

            first_id = extract_trace_id(first)

        with self.tracer.start_as_current_span(
            "investigation-two"
        ) as second:

            second_id = extract_trace_id(second)

        self.assertIsNotNone(first_id)
        self.assertIsNotNone(second_id)

        self.assertNotEqual(
            first_id,
            second_id,
        )

    def test_unsampled_span(self):

        provider = TracerProvider(
            sampler=ALWAYS_OFF,
            shutdown_on_exit=False,
        )

        self.addCleanup(provider.shutdown)

        tracer = provider.get_tracer(
            "unsampled-tests"
        )

        with tracer.start_as_current_span(
            "investigation"
        ) as span:

            self.assertIsNone(
                extract_trace_id(span)
            )

    def test_non_recording_span(self):

        context = SpanContext(
            trace_id=12345,
            span_id=67890,
            is_remote=False,
            trace_flags=TraceFlags(
                TraceFlags.SAMPLED
            ),
        )

        span = NonRecordingSpan(context)

        self.assertIsNone(
            extract_trace_id(span)
        )

    def test_ended_span(self):

        span = self.tracer.start_span(
            "investigation"
        )

        span.end()

        self.assertIsNone(
            extract_trace_id(span)
        )

    def test_context_exception_is_fail_open(self):

        span = Mock()

        span.get_span_context.side_effect = (
            RuntimeError(
                "Synthetic telemetry failure"
            )
        )

        self.assertIsNone(
            extract_trace_id(span)
        )

    def test_zero_trace_id_rejected(self):

        span = Mock()

        context = span.get_span_context.return_value

        context.is_valid = True
        context.trace_flags.sampled = True
        context.trace_id = 0

        span.is_recording.return_value = True

        self.assertIsNone(
            extract_trace_id(span)
        )

    def test_oversized_trace_id_rejected(self):

        span = Mock()

        context = span.get_span_context.return_value

        context.is_valid = True
        context.trace_flags.sampled = True
        context.trace_id = 1 << 128

        span.is_recording.return_value = True

        self.assertIsNone(
            extract_trace_id(span)
        )

    def test_leading_zeros_preserved(self):

        span = Mock()

        context = span.get_span_context.return_value

        context.is_valid = True
        context.trace_flags.sampled = True
        context.trace_id = 1

        span.is_recording.return_value = True

        self.assertEqual(
            extract_trace_id(span),
            "00000000000000000000000000000001",
        )


if __name__ == "__main__":
    unittest.main()
