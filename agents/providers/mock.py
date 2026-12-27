import time

from agents.providers.base import LLMProvider, LLMResponse


class MockProvider(LLMProvider):

    def generate(self, prompt: str) -> LLMResponse:

        if not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        started = time.perf_counter()

        response = (
            "MOCK RESPONSE: Synthetic output for "
            "software integration testing only. "
            "No actual AI inference was performed."
        )

        return {
            "provider": "mock",
            "model": "mock-test-model",
            "response": response,
            "input_tokens": 0,
            "output_tokens": 0,
            "thinking_tokens": None,
            "total_tokens": 0,
            "latency_ms": round(
                (time.perf_counter() - started) * 1000, 2
            ),
            "stop_reason": "MOCK_STOP"
        }
