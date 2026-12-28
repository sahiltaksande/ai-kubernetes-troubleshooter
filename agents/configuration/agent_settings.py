import os

from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(
    PROJECT_ROOT / ".env",
    override=False
)


def read_boolean_env(
    name: str,
    default: bool,
) -> bool:

    value = os.getenv(name)

    if value is None:
        return default

    normalized = value.strip().lower()

    if normalized == "true":
        return True

    if normalized == "false":
        return False

    raise ValueError(
        f"{name} must be true or false."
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

    adaptive_tools_enabled: bool = field(
        default_factory=lambda: read_boolean_env(
            "AGENT_ADAPTIVE_TOOLS_ENABLED",
            False,
        )
    )

    dynamic_budget_enabled: bool = field(
        default_factory=lambda: read_boolean_env(
            "AGENT_DYNAMIC_BUDGET_ENABLED",
            False,
        )
    )

    def __post_init__(self):

        if type(self.dynamic_budget_enabled) is not bool:

            raise TypeError(
                "Dynamic budget flag must be boolean."
            )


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

        if type(self.adaptive_tools_enabled) is not bool:

            raise TypeError(
                "Adaptive tool selection flag must be boolean."
            )


agent_settings = AgentSettings()
