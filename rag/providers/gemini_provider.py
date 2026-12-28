import math
import os
import random
import time

from google import genai
from google.genai import errors, types

from rag.configuration.embedding_settings import (
    EmbeddingSettings,
    embedding_settings,
)

from rag.providers.base import (
    EmbeddingError,
    EmbeddingProvider,
    EmbeddingResult,
)

from rag.providers.rate_limiter import (
    RequestRateLimiter,
)

from rag.providers.embedding_usage import (
    extract_embedding_input_tokens,
)


class GeminiEmbeddingProvider(EmbeddingProvider):

    def __init__(
        self,
        settings: EmbeddingSettings = embedding_settings,
        *,
        client=None,
    ):

        self.settings = settings

        self.rate_limiter = RequestRateLimiter(
            settings.requests_per_minute
        )

        self.owns_client = client is None

        if client is not None:

            self.client = client

        else:

            api_key = os.getenv("GEMINI_API_KEY")

            if not api_key:

                raise EmbeddingError(
                    "Gemini API key is not configured.",
                    code="missing_api_key",
                )

            self.client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=(
                        settings.timeout_seconds
                        * 1000
                    ),
                    retry_options=types.HttpRetryOptions(
                        attempts=1,
                    ),
                ),
            )

    def validate_input(
        self,
        text: str,
    ) -> None:

        if not isinstance(text, str):

            raise EmbeddingError(
                "Embedding input must be text.",
                code="invalid_input",
            )

        if not text.strip():

            raise EmbeddingError(
                "Embedding input cannot be empty.",
                code="invalid_input",
            )

        if len(text) > self.settings.max_input_chars:

            raise EmbeddingError(
                "Embedding input exceeds size limit.",
                code="input_too_large",
            )

    def validate_vector(
        self,
        values,
    ) -> tuple[float, ...]:

        if values is None:

            raise EmbeddingError(
                "Embedding vector is missing.",
                code="invalid_vector",
            )

        if len(values) != self.settings.dimensions:

            raise EmbeddingError(
                "Unexpected embedding dimensions.",
                code="dimension_mismatch",
            )

        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            for value in values
        ):

            raise EmbeddingError(
                "Embedding contains invalid values.",
                code="invalid_vector",
            )

        vector = tuple(
            float(value)
            for value in values
        )

        norm = math.hypot(*vector)

        if not math.isfinite(norm) or norm <= 0:

            raise EmbeddingError(
                "Invalid embedding vector norm.",
                code="invalid_vector",
            )

        # Normalize consistently before storage
        # and similarity search.
        return tuple(
            value / norm
            for value in vector
        )

    @staticmethod
    def classify_api_error(exc):

        status = getattr(
            exc,
            "code",
            None,
        )

        if status == 429:

            return "rate_limited", True

        if status in (401, 403):

            return "provider_access_denied", False

        if status in (400, 404):

            return "provider_request_failed", False

        if (
            isinstance(status, int)
            and 500 <= status <= 599
        ):

            return "provider_unavailable", True

        return "provider_failed", False

    def embed(
        self,
        text: str,
    ) -> EmbeddingResult:

        self.validate_input(text)

        started = time.perf_counter()

        for attempt in range(
            1,
            self.settings.max_attempts + 1,
        ):

            self.rate_limiter.acquire()

            try:

                response = self.client.models.embed_content(
                    model=self.settings.model_id,
                    contents=text,
                    config=types.EmbedContentConfig(
                        output_dimensionality=(
                            self.settings.dimensions
                        ),
                    ),
                )

                embeddings = (
                    response.embeddings or []
                )

                if len(embeddings) != 1:

                    raise EmbeddingError(
                        "Expected exactly one embedding.",
                        code="invalid_response",
                        attempts=attempt,
                    )

                vector = self.validate_vector(
                    embeddings[0].values
                )

                return EmbeddingResult(
                    provider="gemini",
                    model=self.settings.model_id,
                    dimensions=self.settings.dimensions,
                    vector=vector,
                    input_characters=len(text),
                    input_tokens=extract_embedding_input_tokens(
                        response
                    ),
                    latency_ms=round(
                        (
                            time.perf_counter()
                            - started
                        ) * 1000,
                        2,
                    ),
                    attempts=attempt,
                )

            except errors.APIError as exc:

                code, retryable = (
                    self.classify_api_error(exc)
                )

                if (
                    not retryable
                    or attempt >= self.settings.max_attempts
                ):

                    raise EmbeddingError(
                        "Gemini embedding request failed.",
                        code=code,
                        attempts=attempt,
                    ) from None

                delay = min(
                    8.0,
                    2 ** (attempt - 1),
                )

                time.sleep(
                    delay + random.uniform(0, 0.5)
                )

            except EmbeddingError as exc:

                raise EmbeddingError(
                    str(exc),
                    code=exc.code,
                    attempts=attempt,
                ) from None

            except Exception:

                raise EmbeddingError(
                    "Unexpected embedding provider failure.",
                    code="provider_failed",
                    attempts=attempt,
                ) from None

        raise EmbeddingError(
            "Embedding retry limit exhausted.",
            code="retry_exhausted",
            attempts=self.settings.max_attempts,
        )

    def close(self) -> None:

        if self.owns_client:

            self.client.close()
