import time

from dataclasses import dataclass, field

from agents.evaluation.settings import (
    JudgeSettings,
    judge_settings,
)


class JudgeBudgetExceeded(RuntimeError):

    pass


@dataclass
class JudgeBudget:

    settings: JudgeSettings = field(
        default_factory=lambda: judge_settings
    )

    requests: int = 0

    estimated_input_tokens: int = 0

    input_tokens: int | None = None

    output_tokens: int | None = None

    thinking_tokens: int | None = None

    total_tokens: int | None = None

    started_at: float = field(
        default_factory=time.monotonic
    )

    usage_recorded: bool = False

    @property
    def elapsed_seconds(self):

        return time.monotonic() - self.started_at

    @property
    def remaining_seconds(self):

        return max(
            0.0,
            self.settings.timeout_seconds
            - self.elapsed_seconds,
        )

    def check_duration(self):

        if self.remaining_seconds <= 0:

            raise JudgeBudgetExceeded(
                "Judge execution deadline exceeded."
            )

    def reserve_request(
        self,
        estimated_input_tokens: int,
    ):

        self.check_duration()

        if (
            type(estimated_input_tokens) is not int
            or estimated_input_tokens <= 0
        ):

            raise ValueError(
                "Invalid input token estimate."
            )

        if self.requests >= self.settings.max_requests:

            raise JudgeBudgetExceeded(
                "Judge request budget exhausted."
            )

        if (
            estimated_input_tokens
            > self.settings.max_input_tokens
        ):

            raise JudgeBudgetExceeded(
                "Estimated judge input exceeds budget."
            )

        estimated_total = (
            estimated_input_tokens
            + self.settings.max_output_tokens
        )

        if estimated_total > self.settings.max_total_tokens:

            raise JudgeBudgetExceeded(
                "Estimated judge total exceeds budget."
            )

        self.requests += 1

        self.estimated_input_tokens = (
            estimated_input_tokens
        )

    def record_usage(
        self,
        *,
        input_tokens,
        output_tokens,
        thinking_tokens,
        total_tokens,
    ):

        if self.requests == 0:

            raise ValueError(
                "No judge request has been reserved."
            )

        if self.usage_recorded:

            raise ValueError(
                "Judge usage has already been recorded."
            )

        values = (
            input_tokens,
            output_tokens,
            thinking_tokens,
            total_tokens,
        )

        for value in values:

            if value is not None and (
                type(value) is not int
                or value < 0
            ):

                raise ValueError(
                    "Invalid judge token usage."
                )

        self.input_tokens = input_tokens

        self.output_tokens = output_tokens

        self.thinking_tokens = thinking_tokens

        self.total_tokens = total_tokens

        self.usage_recorded = True

        if total_tokens is None:

            raise ValueError(
                "Judge total token usage unavailable."
            )

        if total_tokens > self.settings.max_total_tokens:

            raise JudgeBudgetExceeded(
                "Actual judge token budget exceeded."
            )

        if (
            input_tokens is not None
            and input_tokens
            > self.settings.max_input_tokens
        ):

            raise JudgeBudgetExceeded(
                "Actual judge input budget exceeded."
            )

        if (
            output_tokens is not None
            and output_tokens
            > self.settings.max_output_tokens
        ):

            raise JudgeBudgetExceeded(
                "Actual judge output budget exceeded."
            )

        self.check_duration()

    def summary(self):

        return {
            "requests": self.requests,
            "estimated_input_tokens": (
                self.estimated_input_tokens
            ),
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "thinking_tokens": self.thinking_tokens,
            "total_tokens": self.total_tokens,
            "elapsed_seconds": round(
                self.elapsed_seconds,
                3,
            ),
            "remaining_seconds": round(
                self.remaining_seconds,
                3,
            ),
            "usage_recorded": self.usage_recorded,
        }
