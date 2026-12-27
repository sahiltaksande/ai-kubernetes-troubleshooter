import os

from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(
    dotenv_path=PROJECT_ROOT / ".env",
    override=False,
)


@dataclass(frozen=True)
class EmbeddingSettings:

    model_id: str = "gemini-embedding-2"

    dimensions: int = 768

    timeout_seconds: int = 30

    max_input_chars: int = 10000

    requests_per_minute: int = 30

    max_attempts: int = 3

    def __post_init__(self):

        if not self.model_id.strip():
            raise ValueError("Embedding model is required.")

        if not 128 <= self.dimensions <= 3072:
            raise ValueError("Invalid embedding dimensions.")

        if not 1 <= self.timeout_seconds <= 120:
            raise ValueError("Invalid embedding timeout.")

        if not 200 <= self.max_input_chars <= 50000:
            raise ValueError("Invalid embedding input limit.")

        if not 1 <= self.requests_per_minute <= 1000:
            raise ValueError("Invalid embedding rate limit.")

        if not 1 <= self.max_attempts <= 5:
            raise ValueError("Invalid embedding retry limit.")


def load_embedding_settings() -> EmbeddingSettings:

    return EmbeddingSettings(
        model_id=os.getenv(
            "EMBEDDING_MODEL_ID",
            "gemini-embedding-2",
        ),
        dimensions=int(os.getenv(
            "EMBEDDING_DIMENSIONS",
            "768",
        )),
        timeout_seconds=int(os.getenv(
            "EMBEDDING_TIMEOUT_SECONDS",
            "30",
        )),
        max_input_chars=int(os.getenv(
            "EMBEDDING_MAX_INPUT_CHARS",
            "10000",
        )),
        requests_per_minute=int(os.getenv(
            "EMBEDDING_REQUESTS_PER_MINUTE",
            "30",
        )),
        max_attempts=int(os.getenv(
            "EMBEDDING_MAX_ATTEMPTS",
            "3",
        )),
    )


embedding_settings = load_embedding_settings()
