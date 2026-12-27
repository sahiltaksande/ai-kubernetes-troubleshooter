import os
import re

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(
    dotenv_path=PROJECT_ROOT / ".env",
    override=False,
)


@dataclass(frozen=True)
class VectorStoreSettings:

    url: str = "http://127.0.0.1:6333"

    collection_name: str = "sre_runbooks_v1"

    timeout_seconds: int = 10

    upsert_batch_size: int = 10

    default_top_k: int = 5

    max_top_k: int = 20

    def __post_init__(self):

        parsed = urlsplit(self.url)

        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):

            raise ValueError("Invalid Qdrant URL.")

        if not re.fullmatch(
            r"[a-zA-Z0-9_-]{1,100}",
            self.collection_name,
        ):

            raise ValueError(
                "Invalid collection name."
            )

        if not 1 <= self.timeout_seconds <= 120:

            raise ValueError(
                "Invalid vector store timeout."
            )

        if not 1 <= self.upsert_batch_size <= 100:

            raise ValueError(
                "Invalid upsert batch size."
            )

        if not (
            1 <= self.default_top_k
            <= self.max_top_k <= 100
        ):

            raise ValueError(
                "Invalid retrieval limits."
            )


def load_vector_store_settings():

    return VectorStoreSettings(
        url=os.getenv(
            "QDRANT_URL",
            "http://127.0.0.1:6333",
        ),
        collection_name=os.getenv(
            "QDRANT_COLLECTION",
            "sre_runbooks_v1",
        ),
        timeout_seconds=int(os.getenv(
            "QDRANT_TIMEOUT_SECONDS",
            "10",
        )),
        upsert_batch_size=int(os.getenv(
            "QDRANT_UPSERT_BATCH_SIZE",
            "10",
        )),
        default_top_k=int(os.getenv(
            "RAG_DEFAULT_TOP_K",
            "5",
        )),
        max_top_k=int(os.getenv(
            "RAG_MAX_TOP_K",
            "20",
        )),
    )


vector_store_settings = (
    load_vector_store_settings()
)
