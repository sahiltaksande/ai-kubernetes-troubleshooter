import os
import time

from google import genai
from google.genai import types, errors

from agents.configuration.gemini_settings import gemini_settings
from agents.providers.base import LLMProvider, LLMResponse


class GeminiProvider(LLMProvider):

    def __init__(self):
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            raise RuntimeError("Gemini API key is not configured.")

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=gemini_settings.timeout_ms,
                retry_options=types.HttpRetryOptions(
                    attempts=1
                )
            )
        )

    def generate(self, prompt: str) -> LLMResponse:

        if not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        started = time.perf_counter()

        try:
            response = self.client.models.generate_content(
                model=gemini_settings.model_id,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=gemini_settings.temperature,
                    max_output_tokens=gemini_settings.max_tokens
                )
            )

        except errors.APIError as error:
            code = error.code

            if code == 429:
                message = "Gemini rate limit or quota exceeded."
            elif code in (401, 403):
                message = "Gemini authentication or permission denied."
            elif code == 400:
                message = "Invalid Gemini API request."
            elif code == 404:
                message = "Configured Gemini model not found."
            elif code is not None and code >= 500:
                message = "Gemini service temporarily unavailable."
            else:
                message = "Gemini inference request failed."

            raise RuntimeError(message) from None

        except Exception:
            raise RuntimeError(
                "Gemini inference connection failed."
            ) from None

        latency_ms = round(
            (time.perf_counter() - started) * 1000, 2
        )

        text = response.text or ""

        if not text.strip():
            raise RuntimeError("Gemini returned an empty response.")

        usage = response.usage_metadata

        stop_reason = None

        if response.candidates:
            reason = response.candidates[0].finish_reason

            if reason is not None:
                stop_reason = getattr(reason, "value", str(reason))

        return {
            "provider": "gemini",
            "model": gemini_settings.model_id,
            "response": text,
            "input_tokens": (usage.prompt_token_count or 0) if usage else 0,
            "output_tokens": (usage.candidates_token_count or 0) if usage else 0,
            "thinking_tokens": usage.thoughts_token_count if usage else None,
            "total_tokens": (usage.total_token_count or 0) if usage else 0,
            "latency_ms": latency_ms,
            "stop_reason": stop_reason
        }
