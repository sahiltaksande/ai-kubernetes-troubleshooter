from abc import ABC, abstractmethod
from typing import TypedDict


class LLMResponse(TypedDict):
    provider: str
    model: str
    response: str
    input_tokens: int
    output_tokens: int
    thinking_tokens: int | None
    total_tokens: int
    latency_ms: float
    stop_reason: str | None


class LLMProvider(ABC):

    @abstractmethod
    def generate(self, prompt: str) -> LLMResponse:
        """Generate a response with standardized usage metrics."""
        raise NotImplementedError
