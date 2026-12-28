import unittest

from unittest.mock import Mock, patch

from agents.configuration.telemetry_settings import (
    TelemetrySettings,
)

from agents.observability.telemetry import (
    TelemetryManager,
)


class TestTelemetryLifecycle(unittest.TestCase):

    def create_manager(self, mode="console"):

        settings = TelemetrySettings(
            mode=mode,
            service_name="test-sre-agent",
            environment="test",
            otlp_endpoint="https://example.com/v1/traces",
        )

        manager = TelemetryManager(settings)

        self.addCleanup(manager.shutdown)

        return manager

    def test_exporter_initialization_failure(self):

        manager = self.create_manager("otlp")

        with patch(
            "agents.observability.telemetry.OTLPSpanExporter",
            side_effect=RuntimeError("Exporter failed"),
        ):

            tracer = manager.get_tracer()

            with tracer.start_as_current_span("test") as span:

                self.assertFalse(span.is_recording())

        self.assertTrue(manager.degraded)

        self.assertFalse(manager.force_flush())

    def test_failed_initialization_not_repeated(self):

        manager = self.create_manager("otlp")

        with patch(
            "agents.observability.telemetry.OTLPSpanExporter",
            side_effect=RuntimeError("Exporter failed"),
        ) as exporter:

            first = manager.get_tracer()
            second = manager.get_tracer()

        self.assertIs(first, second)

        exporter.assert_called_once()

    def test_provider_initialization_failure(self):

        manager = self.create_manager()

        with patch(
            "agents.observability.telemetry.TracerProvider",
            side_effect=RuntimeError("Provider failed"),
        ):

            tracer = manager.get_tracer()

        self.assertIsNotNone(tracer)
        self.assertTrue(manager.degraded)

    def test_initialization_cleanup_failure(self):

        manager = self.create_manager("otlp")

        provider = Mock()

        provider.shutdown.side_effect = (
            RuntimeError("Cleanup failed")
        )

        with patch(
            "agents.observability.telemetry.TracerProvider",
            return_value=provider,
        ), patch(
            "agents.observability.telemetry.OTLPSpanExporter",
            side_effect=RuntimeError("Exporter failed"),
        ):

            tracer = manager.get_tracer()

        self.assertIsNotNone(tracer)
        self.assertTrue(manager.degraded)

        provider.shutdown.assert_called_once()

    def test_flush_exception_isolated(self):

        manager = self.create_manager()

        manager.get_tracer()

        with patch.object(
            manager._provider,
            "force_flush",
            side_effect=RuntimeError("Flush failed"),
        ):

            self.assertFalse(manager.force_flush())

    def test_flush_timeout_reported(self):

        manager = self.create_manager()

        manager.get_tracer()

        with patch.object(
            manager._provider,
            "force_flush",
            return_value=False,
        ):

            self.assertFalse(manager.force_flush())

    def test_shutdown_exception_isolated(self):

        manager = self.create_manager()

        manager.get_tracer()

        provider = manager._provider

        original_shutdown = provider.shutdown

        try:

            with patch.object(
                provider,
                "shutdown",
                side_effect=RuntimeError("Shutdown failed"),
            ) as shutdown:

                manager.shutdown()
                manager.shutdown()

                shutdown.assert_called_once()

            self.assertTrue(manager.degraded)

        finally:

            original_shutdown()

    def test_flush_after_shutdown(self):

        manager = self.create_manager()

        manager.get_tracer()

        manager.shutdown()

        self.assertFalse(manager.force_flush())

    def test_disabled_mode_not_degraded(self):

        manager = self.create_manager("disabled")

        manager.get_tracer()

        self.assertFalse(manager.degraded)
        self.assertTrue(manager.force_flush())


if __name__ == "__main__":
    unittest.main()
