import math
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
class RetrievalSettings:

    score_threshold: float = 0.60

    max_query_chars: int = 4000

    max_context_chars: int = 6000

    def __post_init__(self):

        if (
            not math.isfinite(self.score_threshold)
            or not 0 <= self.score_threshold <= 1
        ):

            raise ValueError(
                "Invalid retrieval score threshold."
            )

        if not 100 <= self.max_query_chars <= 10000:

            raise ValueError(
                "Invalid retrieval query limit."
            )

        if not 500 <= self.max_context_chars <= 30000:

            raise ValueError(
                "Invalid retrieval context limit."
            )


def load_retrieval_settings():

    return RetrievalSettings(
        score_threshold=float(os.getenv(
            "RAG_SCORE_THRESHOLD",
            "0.60",
        )),
        max_query_chars=int(os.getenv(
            "RAG_MAX_QUERY_CHARS",
            "4000",
        )),
        max_context_chars=int(os.getenv(
            "RAG_MAX_CONTEXT_CHARS",
            "6000",
        )),
    )


retrieval_settings = load_retrieval_settings()
