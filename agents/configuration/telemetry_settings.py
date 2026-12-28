import math
import os

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[2]

load_dotenv(ROOT_DIR / ".env", override=False)


@dataclass(frozen=True)
class TelemetrySettings:

    mode: str = field(
        default_factory=lambda: os.getenv(
            "TELEMETRY_MODE", "disabled"
        ).strip().lower()
    )

    service_name: str = field(
        default_factory=lambda: os.getenv(
            "TELEMETRY_SERVICE_NAME", "ai-sre-agent"
        ).strip()
    )

    environment: str = field(
        default_factory=lambda: os.getenv(
            "TELEMETRY_ENVIRONMENT", "local"
        ).strip()
    )

    sample_ratio: float = field(
        default_factory=lambda: float(
            os.getenv("TELEMETRY_SAMPLE_RATIO", "1.0")
        )
    )

    otlp_endpoint: str = field(
        default_factory=lambda: os.getenv(
            "TELEMETRY_OTLP_ENDPOINT", ""
        ).strip()
    )

    otlp_headers: str = field(
        default_factory=lambda: os.getenv(
            "TELEMETRY_OTLP_HEADERS", ""
        ).strip(),
        repr=False
    )

    export_timeout_seconds: int = field(
        default_factory=lambda: int(
            os.getenv(
                "TELEMETRY_EXPORT_TIMEOUT_SECONDS", "10"
            )
        )
    )

    def __post_init__(self):

        if self.mode not in {
            "disabled",
            "console",
            "otlp"
        }:
            raise ValueError(
                "Invalid telemetry mode."
            )

        if not self.service_name or len(self.service_name) > 128:
            raise ValueError(
                "Invalid telemetry service name."
            )

        if not self.environment or len(self.environment) > 64:
            raise ValueError(
                "Invalid telemetry environment."
            )

        if (
            isinstance(self.sample_ratio, bool)
            or not isinstance(self.sample_ratio, (int, float))
            or not math.isfinite(self.sample_ratio)
            or not 0.0 <= self.sample_ratio <= 1.0
        ):
            raise ValueError(
                "Telemetry sample ratio must be between 0 and 1."
            )

        if (
            type(self.export_timeout_seconds) is not int
            or not 1 <= self.export_timeout_seconds <= 60
        ):
            raise ValueError(
                "Telemetry export timeout must be between "
                "1 and 60 seconds."
            )

        if self.mode == "otlp":

            if not self.otlp_endpoint:
                raise ValueError(
                    "OTLP endpoint is required in OTLP mode."
                )

            endpoint = urlsplit(self.otlp_endpoint)

            if (
                endpoint.scheme not in {"http", "https"}
                or not endpoint.hostname
                or endpoint.username is not None
                or endpoint.password is not None
                or endpoint.query
                or endpoint.fragment
            ):
                raise ValueError(
                    "Invalid OTLP endpoint."
                )

            if endpoint.scheme == "http":
                if endpoint.hostname not in {
                    "localhost",
                    "127.0.0.1",
                    "::1"
                }:
                    raise ValueError(
                        "Remote OTLP endpoints must use HTTPS."
                    )

    @property
    def enabled(self) -> bool:

        return self.mode != "disabled"


telemetry_settings = TelemetrySettings()
