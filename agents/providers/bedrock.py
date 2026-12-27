import time

import boto3
from botocore.config import Config

from agents.configuration.settings import settings
from agents.providers.base import LLMProvider, LLMResponse


class BedrockProvider(LLMProvider):

    def __init__(self):
        self.client = boto3.client(
            "bedrock-runtime",
            region_name=settings.region,
            config=Config(
                connect_timeout=settings.connect_timeout,
                read_timeout=settings.read_timeout,
                retries={
                    "total_max_attempts": settings.total_max_attempts,
                    "mode": "standard"
                }
            )
        )

    def generate(self, prompt: str) -> LLMResponse:

        if not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        started = time.perf_counter()

        response = self.client.converse(
            modelId=settings.model_id,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"text": prompt}
                    ]
                }
            ],
            inferenceConfig={
                "maxTokens": settings.max_tokens,
                "temperature": settings.temperature
            }
        )

        latency_ms = round(
            (time.perf_counter() - started) * 1000, 2
        )

        content = response["output"]["message"]["content"]

        text = "\n".join(
            block["text"]
            for block in content
            if "text" in block
        )

        if not text.strip():
            raise RuntimeError(
                "Bedrock returned an empty response."
            )

        usage = response.get("usage", {})

        return {
            "provider": "bedrock",
            "model": settings.model_id,
            "response": text,
            "input_tokens": usage.get("inputTokens", 0),
            "output_tokens": usage.get("outputTokens", 0),
            "thinking_tokens": None,
            "total_tokens": usage.get("totalTokens", 0),
            "latency_ms": latency_ms,
            "stop_reason": response.get("stopReason")
        }
