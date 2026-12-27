import os

from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(
    PROJECT_ROOT / ".env",
    override=False,
)


def parse_boolean(value: str) -> bool:

    normalized = value.strip().lower()

    if normalized in ("true", "1", "yes"):
        return True

    if normalized in ("false", "0", "no"):
        return False

    raise ValueError(
        "Invalid boolean configuration value."
    )


@dataclass(frozen=True)
class AgentRAGSettings:

    enabled: bool = field(
        default_factory=lambda: parse_boolean(
            os.getenv(
                "AGENT_RAG_ENABLED",
                "true",
            )
        )
    )

    timeout_seconds: int = field(
        default_factory=lambda: int(
            os.getenv(
                "AGENT_RAG_TIMEOUT_SECONDS",
                "20",
            )
        )
    )

    max_requests: int = field(
        default_factory=lambda: int(
            os.getenv(
                "AGENT_RAG_MAX_REQUESTS",
                "1",
            )
        )
    )

    failure_mode: str = field(
        default_factory=lambda: os.getenv(
            "AGENT_RAG_FAILURE_MODE",
            "continue",
        ).strip().lower()
    )

    def __post_init__(self):

        if type(self.enabled) is not bool:

            raise ValueError(
                "RAG enabled must be a boolean."
            )

        if (
            type(self.timeout_seconds) is not int
            or not 1 <= self.timeout_seconds <= 60
        ):

            raise ValueError(
                "RAG timeout must be between "
                "1 and 60 seconds."
            )

        if (
            type(self.max_requests) is not int
            or self.max_requests != 1
        ):

            raise ValueError(
                "Only one RAG retrieval per "
                "investigation is currently supported."
            )

        if self.failure_mode not in (
            "continue",
            "abort",
        ):

            raise ValueError(
                "RAG failure mode must be "
                "'continue' or 'abort'."
            )


agent_rag_settings = AgentRAGSettings()
