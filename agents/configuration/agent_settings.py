import os

from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(
    PROJECT_ROOT / ".env",
    override=False
)


@dataclass(frozen=True)
class AgentSettings:

    max_llm_requests: int = field(
        default_factory=lambda: int(
            os.getenv("AGENT_MAX_LLM_REQUESTS", "8")
        )
    )

    max_tool_calls: int = field(
        default_factory=lambda: int(
            os.getenv("AGENT_MAX_TOOL_CALLS", "12")
        )
    )

    max_total_tokens: int = field(
        default_factory=lambda: int(
            os.getenv("AGENT_MAX_TOTAL_TOKENS", "20000")
        )
    )

    max_duration_seconds: int = field(
        default_factory=lambda: int(
            os.getenv("AGENT_MAX_DURATION_SECONDS", "180")
        )
    )

    def __post_init__(self):

        limits = (
            self.max_llm_requests,
            self.max_tool_calls,
            self.max_total_tokens,
            self.max_duration_seconds
        )

        if any(value <= 0 for value in limits):

            raise ValueError(
                "Investigation limits must be positive."
            )


agent_settings = AgentSettings()
