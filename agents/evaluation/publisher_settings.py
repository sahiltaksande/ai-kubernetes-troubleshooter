import os
import re

from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[2]

load_dotenv(
    ROOT_DIR / ".env",
    override=False,
)


def read_enabled():

    value = os.getenv(
        "EVALUATION_PUBLISH_ENABLED",
        "false",
    ).strip().lower()

    if value not in ("true", "false"):

        raise ValueError(
            "Invalid evaluation publishing flag."
        )

    return value == "true"


@dataclass(frozen=True)
class PublisherSettings:

    enabled: bool = field(
        default_factory=read_enabled
    )

    project_id: str = field(
        default_factory=lambda: os.getenv(
            "LANGFUSE_PROJECT_ID",
            "",
        ).strip()
    )

    secret_key: str = field(
        default_factory=lambda: os.getenv(
            "LANGFUSE_SCORE_SECRET_KEY",
            "",
        ).strip(),
        repr=False,
    )

    timeout_seconds: int = field(
        default_factory=lambda: int(
            os.getenv(
                "EVALUATION_PUBLISH_TIMEOUT_SECONDS",
                "10",
            )
        )
    )

    def __post_init__(self):

        if type(self.enabled) is not bool:

            raise ValueError(
                "Invalid publisher enabled setting."
            )

        if (
            type(self.timeout_seconds) is not int
            or not 1 <= self.timeout_seconds <= 30
        ):

            raise ValueError(
                "Invalid publisher timeout."
            )

        if self.enabled:

            if not re.fullmatch(
                r"[A-Za-z0-9_-]{1,128}",
                self.project_id,
            ):

                raise ValueError(
                    "Invalid Langfuse project ID."
                )

            if not re.fullmatch(
                r"sk-lf-[A-Za-z0-9_-]{1,256}",
                self.secret_key,
            ):

                raise ValueError(
                    "Invalid Langfuse score secret key."
                )

    @property
    def endpoint(self):

        return (
            "https://cloud.langfuse.com"
            "/api/public/scores"
        )
