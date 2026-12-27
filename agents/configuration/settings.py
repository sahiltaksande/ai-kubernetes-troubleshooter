import os
from dataclasses import dataclass


@dataclass(frozen=True)
class BedrockSettings:
    region: str = os.getenv(
        "AWS_REGION", "ap-south-1"
    )

    model_id: str = os.getenv(
        "BEDROCK_MODEL_ID",
        "in.anthropic.claude-haiku-4-5-20251001-v1:0"
    )

    max_tokens: int = int(
        os.getenv("BEDROCK_MAX_TOKENS", "1024")
    )

    temperature: float = float(
        os.getenv("BEDROCK_TEMPERATURE", "0.0")
    )

    connect_timeout: int = 10
    read_timeout: int = 60
    total_max_attempts: int = 1


settings = BedrockSettings()
