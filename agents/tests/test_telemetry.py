import io
import json
import unittest

from contextlib import redirect_stdout
from unittest.mock import patch

from agents.configuration.telemetry_settings import (
    TelemetrySettings,
)

from agents.observability.telemetry import (
    TelemetryManager,
)


class TestTelemetryManager(unittest.TestCase):

    def create_manager(self, mode="console", **kwargs):

        settings = TelemetrySettings(
            mode=mode,
            service_name="test-sre-agent",
            environment="test",
            **kwargs,
        )

        manager = TelemetryManager(settings)

        self.addCleanup(manager.shutdown)

        return manager

    def test_disabled_mode(self):

        manager = self.create_manager(
            mode="disabled"
        )

        tracer = manager.get_tracer()

        with tracer.start_as_current_span("test") as span:

            self.assertFalse(span.is_recording())

        self.assertTrue(manager.force_flush())

    def test_lazy_initialization(self):

        manager = self.create_manager()

        self.assertIsNone(manager._provider)

        manager.get_tracer()

        self.assertIsNotNone(manager._provider)

    def test_tracer_reuse(self):

        manager = self.create_manager()

        first = manager.get_tracer()
        second = manager.get_tracer()

        self.assertIs(first, second)

    def test_console_export(self):

        output = io.StringIO()

        with redirect_stdout(output):

            manager = self.create_manager()

            tracer = manager.get_tracer()

            with tracer.start_as_current_span(
                "test.investigation"
            ) as span:

                span.set_attribute(
                    "sre.test.success",
                    True
                )

            self.assertTrue(manager.force_flush())

        exported = json.loads(output.getvalue())

        self.assertEqual(
            exported["name"],
            "test.investigation"
        )

        self.assertTrue(
            exported["attributes"]["sre.test.success"]
        )

    def test_parent_child_relationship(self):

        manager = self.create_manager()

        tracer = manager.get_tracer()

        with tracer.start_as_current_span(
            "parent"
        ) as parent:

            with tracer.start_as_current_span(
                "child"
            ) as child:

                self.assertEqual(
                    parent.get_span_context().trace_id,
                    child.get_span_context().trace_id
                )

                self.assertEqual(
                    parent.get_span_context().span_id,
                    child.parent.span_id
                )

                self.assertNotEqual(
                    parent.get_span_context().span_id,
                    child.get_span_context().span_id
                )

    def test_zero_sampling(self):

        manager = self.create_manager(
            sample_ratio=0.0
        )

        tracer = manager.get_tracer()

        with tracer.start_as_current_span("test") as span:

            self.assertFalse(span.is_recording())

    def test_full_sampling(self):

        manager = self.create_manager(
            sample_ratio=1.0
        )

        tracer = manager.get_tracer()

        with tracer.start_as_current_span("test") as span:

            self.assertTrue(span.is_recording())

    def test_flush_before_initialization(self):

        manager = self.create_manager()

        self.assertTrue(manager.force_flush())

    def test_shutdown_is_idempotent(self):

        manager = self.create_manager()

        manager.get_tracer()

        manager.shutdown()
        manager.shutdown()

        self.assertTrue(manager._closed)

    def test_initialization_after_shutdown(self):

        manager = self.create_manager()

        manager.shutdown()

        with self.assertRaises(RuntimeError):

            manager.get_tracer()

    def test_otlp_exporter_configuration(self):

        with patch(
            "agents.observability.telemetry.OTLPSpanExporter"
        ) as exporter:

            manager = self.create_manager(
                mode="otlp",
                otlp_endpoint=(
                    "https://example.com/v1/traces"
                ),
                otlp_headers="authorization=test-token",
                export_timeout_seconds=5,
            )

            manager.get_tracer()

            exporter.assert_called_once_with(
                endpoint=(
                    "https://example.com/v1/traces"
                ),
                headers={
                    "authorization": "test-token",
                },
                timeout=5,
            )

            manager.shutdown()

    def test_otlp_basic_auth_header_decoding(self):

        with patch(
            "agents.observability.telemetry.OTLPSpanExporter"
        ) as exporter:

            manager = self.create_manager(
                mode="otlp",
                otlp_endpoint=(
                    "https://example.com/v1/traces"
                ),
                otlp_headers=(
                    "Authorization=Basic%20dGVzdDp0ZXN0"
                ),
                export_timeout_seconds=5,
            )

            manager.get_tracer()

            exporter.assert_called_once_with(
                endpoint=(
                    "https://example.com/v1/traces"
                ),
                headers={
                    "authorization": "Basic dGVzdDp0ZXN0",
                },
                timeout=5,
            )

            manager.shutdown()

    def test_otlp_multiple_headers(self):

        with patch(
            "agents.observability.telemetry.OTLPSpanExporter"
        ) as exporter:

            manager = self.create_manager(
                mode="otlp",
                otlp_endpoint=(
                    "https://example.com/v1/traces"
                ),
                otlp_headers=(
                    "Authorization=Basic%20dGVzdDp0ZXN0,"
                    "X-Environment=test"
                ),
                export_timeout_seconds=5,
            )

            manager.get_tracer()

            exporter.assert_called_once_with(
                endpoint=(
                    "https://example.com/v1/traces"
                ),
                headers={
                    "authorization": "Basic dGVzdDp0ZXN0",
                    "x-environment": "test",
                },
                timeout=5,
            )

            manager.shutdown()


if __name__ == "__main__":
    unittest.main()
