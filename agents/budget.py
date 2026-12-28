import time

from dataclasses import dataclass, field

from agents.configuration.agent_settings import (
    AgentSettings,
    agent_settings
)


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class InvestigationBudget:

    limits: AgentSettings = field(
        default_factory=lambda: agent_settings
    )

    llm_requests: int = field(default=0, init=False)
    tool_calls: int = field(default=0, init=False)

    input_tokens: int = field(default=0, init=False)
    output_tokens: int = field(default=0, init=False)
    thinking_tokens: int = field(default=0, init=False)
    total_tokens: int = field(default=0, init=False)

    usage_recorded_requests: int = field(
        default=0, init=False
    )

    complete_usage_requests: int = field(
        default=0, init=False
    )

    started_at: float = field(
        default_factory=time.monotonic,
        init=False
    )

    @property
    def elapsed_seconds(self) -> float:
        return time.monotonic() - self.started_at

    @property
    def remaining_seconds(self) -> float:
        return max(
            0.0,
            self.limits.max_duration_seconds
            - self.elapsed_seconds
        )

    @property
    def unknown_usage_requests(self) -> int:

        return (
            self.llm_requests
            - self.complete_usage_requests
        )

    @property
    def usage_complete(self) -> bool:

        return (
            self.llm_requests
            == self.complete_usage_requests
        )

    def check_duration(self):

        if self.remaining_seconds <= 0:
            raise BudgetExceeded(
                "Investigation duration limit exceeded."
            )

    def reserve_llm_request(
        self,
        estimated_tokens: int
    ):

        self.check_duration()

        if (
            type(estimated_tokens) is not int
            or estimated_tokens <= 0
        ):

            raise ValueError(
                "Estimated tokens must be positive integers."
            )

        if self.llm_requests >= self.limits.max_llm_requests:
            raise BudgetExceeded(
                "LLM request limit reached."
            )

        if (
            self.total_tokens + estimated_tokens
            > self.limits.max_total_tokens
        ):
            raise BudgetExceeded(
                "Insufficient remaining token budget."
            )

        self.llm_requests += 1

    def record_usage(
        self,
        input_tokens: int,
        output_tokens: int,
        total_tokens: int,
        thinking_tokens: int = 0,
        *,
        usage_complete: bool = True
    ):

        values = (
            input_tokens,
            output_tokens,
            total_tokens,
            thinking_tokens
        )

        if any(
            type(value) is not int or value < 0
            for value in values
        ):

            raise ValueError("Invalid token usage.")

        if type(usage_complete) is not bool:

            raise ValueError(
                "Invalid usage completeness flag."
            )

        if (
            self.usage_recorded_requests
            >= self.llm_requests
        ):

            raise ValueError(
                "No reserved LLM request awaiting usage."
            )

        reconciled = (
            input_tokens
            + output_tokens
            + thinking_tokens
            == total_tokens
        )

        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.thinking_tokens += thinking_tokens
        self.total_tokens += total_tokens

        self.usage_recorded_requests += 1

        if usage_complete and reconciled:

            self.complete_usage_requests += 1

        if self.total_tokens > self.limits.max_total_tokens:
            raise BudgetExceeded(
                "Actual token consumption exceeded budget."
            )

    def reserve_tool_call(self):

        self.check_duration()

        if self.tool_calls >= self.limits.max_tool_calls:
            raise BudgetExceeded(
                "MCP tool call limit reached."
            )

        self.tool_calls += 1

    def summary(self) -> dict:

        return {
            "llm_requests": self.llm_requests,
            "tool_calls": self.tool_calls,

            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "thinking_tokens": self.thinking_tokens,
            "total_tokens": self.total_tokens,

            "usage_recorded_requests": (
                self.usage_recorded_requests
            ),

            "complete_usage_requests": (
                self.complete_usage_requests
            ),

            "unknown_usage_requests": (
                self.unknown_usage_requests
            ),

            "usage_complete": self.usage_complete,

            "elapsed_seconds": round(
                self.elapsed_seconds, 3
            ),

            "remaining_tokens": max(
                0,
                self.limits.max_total_tokens
                - self.total_tokens
            ),

            "remaining_llm_requests": max(
                0,
                self.limits.max_llm_requests
                - self.llm_requests
            ),

            "remaining_tool_calls": max(
                0,
                self.limits.max_tool_calls
                - self.tool_calls
            )
        }
