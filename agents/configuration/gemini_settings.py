import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(
    dotenv_path=PROJECT_ROOT / ".env",
    override=False
)


@dataclass(frozen=True)
class GeminiSettings:

    model_id: str = field(
        default_factory=lambda: os.getenv(
            "GEMINI_MODEL_ID",
            "gemini-3.5-flash-lite"
        )
    )

    max_tokens: int = field(
        default_factory=lambda: int(
            os.getenv("GEMINI_MAX_TOKENS", "1024")
        )
    )

    temperature: float = field(
        default_factory=lambda: float(
            os.getenv("GEMINI_TEMPERATURE", "0.0")
        )
    )

    timeout_ms: int = 60000

    def __post_init__(self):
        if not 1 <= self.max_tokens <= 4096:
            raise ValueError("Invalid Gemini output token limit.")

        if not 0.0 <= self.temperature <= 1.0:
            raise ValueError("Invalid Gemini temperature.")


gemini_settings = GeminiSettings()
