import sys

from threading import Lock
from opentelemetry.util.re import parse_env_headers

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
)
from opentelemetry.sdk.trace.sampling import (
    ParentBased,
    TraceIdRatioBased,
)
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter,
)

from agents.configuration.telemetry_settings import (
    TelemetrySettings,
    telemetry_settings,
)


class TelemetryManager:

    def __init__(
        self,
        settings: TelemetrySettings = telemetry_settings,
    ):

        self.settings = settings
        self._provider = None
        self._tracer = None
        self._lock = Lock()
        self._closed = False
        self._degraded = False

    @property
    def degraded(self):

        return self._degraded

    def initialize(self):

        with self._lock:

            if self._closed:
                raise RuntimeError(
                    "Telemetry manager has been closed."
                )

            if self._tracer is not None:
                return self._tracer

            if not self.settings.enabled:

                self._tracer = (
                    trace.NoOpTracerProvider()
                    .get_tracer("ai-sre-platform")
                )

                return self._tracer

            provider = None

            try:

                resource = Resource.create({
                    "service.name": self.settings.service_name,
                    "deployment.environment.name":
                        self.settings.environment,
                })

                sampler = ParentBased(
                    TraceIdRatioBased(
                        self.settings.sample_ratio
                    )
                )

                provider = TracerProvider(
                    resource=resource,
                    sampler=sampler,
                    shutdown_on_exit=False,
                )

                if self.settings.mode == "console":

                    exporter = ConsoleSpanExporter(
                        out=sys.stdout
                    )

                    processor = SimpleSpanProcessor(
                        exporter
                    )

                elif self.settings.mode == "otlp":

                    exporter = OTLPSpanExporter(
                        endpoint=self.settings.otlp_endpoint,
                        headers=parse_env_headers(
                            self.settings.otlp_headers
                        ),
                        timeout=(
                            self.settings.export_timeout_seconds
                        ),
                    )

                    processor = BatchSpanProcessor(
                        exporter
                    )

                else:

                    raise ValueError(
                        "Unsupported telemetry mode."
                    )

                provider.add_span_processor(processor)

                tracer = provider.get_tracer(
                    "ai-sre-platform"
                )

            except Exception:

                if provider is not None:

                    try:

                        provider.shutdown()

                    except Exception:

                        pass

                self._degraded = True

                self._tracer = (
                    trace.NoOpTracerProvider()
                    .get_tracer("ai-sre-platform")
                )

                return self._tracer

            self._provider = provider
            self._tracer = tracer

            return self._tracer

    def get_tracer(self):

        return self.initialize()

    def force_flush(self) -> bool:

        with self._lock:

            if self._degraded:
                return False

            if self._closed:
                return False

            if self._provider is None:
                return True

            try:

                return self._provider.force_flush(
                    timeout_millis=(
                        self.settings.export_timeout_seconds
                        * 1000
                    )
                )

            except Exception:

                return False

    def shutdown(self):

        with self._lock:

            if self._closed:
                return

            self._closed = True

            if self._provider is not None:

                try:

                    self._provider.shutdown()

                except Exception:

                    self._degraded = True


telemetry_manager = TelemetryManager()


def get_tracer():

    return telemetry_manager.get_tracer()


def flush_telemetry() -> bool:

    return telemetry_manager.force_flush()


def shutdown_telemetry():

    telemetry_manager.shutdown()
