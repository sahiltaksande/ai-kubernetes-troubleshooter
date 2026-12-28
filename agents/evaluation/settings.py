import os

from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(
    PROJECT_ROOT / ".env",
    override=False,
)


def read_bool(name, default):

    value = os.getenv(name, str(default)).strip().lower()

    if value not in {"true", "false"}:

        raise ValueError(
            f"{name} must be true or false."
        )

    return value == "true"


def read_int(name, default, minimum, maximum):

    try:

        value = int(os.getenv(name, str(default)))

    except ValueError:

        raise ValueError(
            f"{name} must be an integer."
        ) from None

    if not minimum <= value <= maximum:

        raise ValueError(
            f"{name} must be between "
            f"{minimum} and {maximum}."
        )

    return value


@dataclass(frozen=True)
class JudgeSettings:

    enabled: bool = field(
        default_factory=lambda: read_bool(
            "EVALUATION_JUDGE_ENABLED",
            False,
        )
    )

    provider: str = field(
        default_factory=lambda: os.getenv(
            "EVALUATION_JUDGE_PROVIDER",
            "gemini",
        ).strip().lower()
    )

    model: str = field(
        default_factory=lambda: os.getenv(
            "EVALUATION_JUDGE_MODEL",
            "gemini-3.5-flash-lite",
        ).strip()
    )

    temperature: float = 0.0

    max_requests: int = 1

    max_input_tokens: int = field(
        default_factory=lambda: read_int(
            "EVALUATION_JUDGE_MAX_INPUT_TOKENS",
            24000,
            1000,
            100000,
        )
    )

    max_output_tokens: int = field(
        default_factory=lambda: read_int(
            "EVALUATION_JUDGE_MAX_OUTPUT_TOKENS",
            4096,
            1024,
            8192,
        )
    )

    max_total_tokens: int = field(
        default_factory=lambda: read_int(
            "EVALUATION_JUDGE_MAX_TOTAL_TOKENS",
            32000,
            2048,
            120000,
        )
    )

    timeout_seconds: int = field(
        default_factory=lambda: read_int(
            "EVALUATION_JUDGE_TIMEOUT_SECONDS",
            60,
            5,
            180,
        )
    )

    max_claims: int = field(
        default_factory=lambda: read_int(
            "EVALUATION_JUDGE_MAX_CLAIMS",
            30,
            1,
            100,
        )
    )

    def __post_init__(self):

        if self.provider != "gemini":

            raise ValueError(
                "Unsupported semantic judge provider."
            )

        if not self.model or len(self.model) > 200:

            raise ValueError(
                "Invalid semantic judge model."
            )

        if self.temperature != 0.0:

            raise ValueError(
                "Judge temperature must be zero."
            )

        if self.max_requests != 1:

            raise ValueError(
                "Only one judge request is permitted."
            )

        limits = (
            (self.max_input_tokens, 1000, 100000),
            (self.max_output_tokens, 1024, 8192),
            (self.max_total_tokens, 2048, 120000),
            (self.timeout_seconds, 5, 180),
            (self.max_claims, 1, 100),
        )

        for value, minimum, maximum in limits:

            if (
                type(value) is not int
                or not minimum <= value <= maximum
            ):

                raise ValueError(
                    "Invalid semantic judge limit."
                )

        if (
            self.max_input_tokens
            + self.max_output_tokens
            > self.max_total_tokens
        ):

            raise ValueError(
                "Input and output allowances exceed "
                "the judge total token budget."
            )


judge_settings = JudgeSettings()
