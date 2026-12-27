import os
from pathlib import Path

from dotenv import load_dotenv

from agents.providers.base import LLMProvider


PROJECT_ROOT = Path(__file__).resolve().parents[2]

load_dotenv(
    dotenv_path=PROJECT_ROOT / ".env",
    override=False
)


def create_provider(
    provider_name: str | None = None
) -> LLMProvider:

    selected = (
        provider_name
        if provider_name is not None
        else os.getenv("LLM_PROVIDER", "mock")
    ).strip().lower()

    if selected == "gemini":
        from agents.providers.gemini import GeminiProvider

        return GeminiProvider()

    if selected == "bedrock":
        from agents.providers.bedrock import BedrockProvider

        return BedrockProvider()

    if selected == "mock":
        from agents.providers.mock import MockProvider

        return MockProvider()

    raise ValueError(
        "Unsupported LLM provider. "
        "Allowed providers: gemini, bedrock, mock."
    )
