import math
import unittest

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from google.genai import errors

from rag.configuration.embedding_settings import (
    EmbeddingSettings,
)

from rag.providers.base import (
    EmbeddingError,
    EmbeddingResult,
)

from rag.providers.gemini_provider import (
    GeminiEmbeddingProvider,
)


class TestGeminiEmbeddingProvider(unittest.TestCase):

    def setUp(self):

        self.settings = EmbeddingSettings(
            dimensions=768,
            requests_per_minute=30,
            max_attempts=3,
        )

        self.client = MagicMock()

        self.provider = GeminiEmbeddingProvider(
            settings=self.settings,
            client=self.client,
        )

        self.provider.rate_limiter = MagicMock()

        self.api = (
            self.client.models.embed_content
        )

        self.vector = [0.5] * 768

        self.api.return_value = (
            self.make_response(self.vector)
        )

    @staticmethod
    def make_response(values):

        return SimpleNamespace(
            embeddings=[
                SimpleNamespace(values=values)
            ]
        )

    @staticmethod
    def make_api_error(status):

        return errors.APIError(
            status,
            {
                "error": {
                    "code": status,
                    "message": "Synthetic API failure",
                    "status": "UNKNOWN",
                }
            },
        )

    def assert_error_code(
        self,
        code,
        text="Kubernetes OOMKilled",
    ):

        with self.assertRaises(
            EmbeddingError
        ) as context:

            self.provider.embed(text)

        self.assertEqual(
            context.exception.code,
            code,
        )

        return context.exception

    def test_successful_embedding(self):

        result = self.provider.embed(
            "Kubernetes OOMKilled"
        )

        self.assertIsInstance(
            result,
            EmbeddingResult,
        )

        self.assertEqual(
            result.provider,
            "gemini",
        )

        self.assertEqual(
            result.model,
            self.settings.model_id,
        )

        self.assertEqual(
            len(result.vector),
            768,
        )

        self.assertEqual(
            result.attempts,
            1,
        )

    def test_vector_normalization(self):

        result = self.provider.embed(
            "Test input"
        )

        self.assertTrue(
            math.isclose(
                math.hypot(*result.vector),
                1.0,
                abs_tol=1e-6,
            )
        )

    def test_single_input_per_request(self):

        self.provider.embed("Test input")

        arguments = self.api.call_args.kwargs

        self.assertEqual(
            arguments["contents"],
            "Test input",
        )

        self.assertEqual(
            arguments["config"].output_dimensionality,
            768,
        )

        self.api.assert_called_once()

    def test_input_character_tracking(self):

        text = "Container memory limit exceeded"

        result = self.provider.embed(text)

        self.assertEqual(
            result.input_characters,
            len(text),
        )

    def test_unknown_token_usage_not_invented(self):

        result = self.provider.embed(
            "Test input"
        )

        self.assertIsNone(
            result.input_tokens
        )

    def test_latency_tracking(self):

        result = self.provider.embed(
            "Test input"
        )

        self.assertGreaterEqual(
            result.latency_ms,
            0,
        )

    def test_empty_input_rejected(self):

        self.assert_error_code(
            "invalid_input",
            "",
        )

        self.api.assert_not_called()

    def test_whitespace_input_rejected(self):

        self.assert_error_code(
            "invalid_input",
            "   \n\t",
        )

        self.api.assert_not_called()

    def test_non_string_input_rejected(self):

        self.assert_error_code(
            "invalid_input",
            ["test"],
        )

        self.api.assert_not_called()

    def test_oversized_input_rejected(self):

        text = "x" * (
            self.settings.max_input_chars + 1
        )

        self.assert_error_code(
            "input_too_large",
            text,
        )

        self.api.assert_not_called()

    def test_dimension_mismatch_rejected(self):

        self.api.return_value = (
            self.make_response([0.5] * 128)
        )

        self.assert_error_code(
            "dimension_mismatch"
        )

        self.api.assert_called_once()

    def test_missing_vector_rejected(self):

        self.api.return_value = (
            self.make_response(None)
        )

        self.assert_error_code(
            "invalid_vector"
        )

    def test_nan_rejected(self):

        vector = self.vector.copy()
        vector[0] = float("nan")

        self.api.return_value = (
            self.make_response(vector)
        )

        self.assert_error_code(
            "invalid_vector"
        )

    def test_infinity_rejected(self):

        vector = self.vector.copy()
        vector[0] = float("inf")

        self.api.return_value = (
            self.make_response(vector)
        )

        self.assert_error_code(
            "invalid_vector"
        )

    def test_boolean_vector_value_rejected(self):

        vector = self.vector.copy()
        vector[0] = True

        self.api.return_value = (
            self.make_response(vector)
        )

        self.assert_error_code(
            "invalid_vector"
        )

    def test_zero_vector_rejected(self):

        self.api.return_value = (
            self.make_response([0.0] * 768)
        )

        self.assert_error_code(
            "invalid_vector"
        )

    def test_empty_embedding_response_rejected(self):

        self.api.return_value = SimpleNamespace(
            embeddings=[]
        )

        self.assert_error_code(
            "invalid_response"
        )

    def test_multiple_embeddings_rejected(self):

        self.api.return_value = SimpleNamespace(
            embeddings=[
                SimpleNamespace(values=self.vector),
                SimpleNamespace(values=self.vector),
            ]
        )

        self.assert_error_code(
            "invalid_response"
        )

    @patch("rag.providers.gemini_provider.time.sleep")
    def test_rate_limit_retry(self, sleep):

        self.api.side_effect = [
            self.make_api_error(429),
            self.make_response(self.vector),
        ]

        result = self.provider.embed(
            "Test input"
        )

        self.assertEqual(result.attempts, 2)
        self.assertEqual(self.api.call_count, 2)

        sleep.assert_called_once()

    @patch("rag.providers.gemini_provider.time.sleep")
    def test_server_error_retry(self, sleep):

        self.api.side_effect = [
            self.make_api_error(503),
            self.make_response(self.vector),
        ]

        result = self.provider.embed(
            "Test input"
        )

        self.assertEqual(result.attempts, 2)
        self.assertEqual(self.api.call_count, 2)

    @patch("rag.providers.gemini_provider.time.sleep")
    def test_retry_limit_enforced(self, sleep):

        self.api.side_effect = (
            self.make_api_error(503)
        )

        error = self.assert_error_code(
            "provider_unavailable"
        )

        self.assertEqual(error.attempts, 3)
        self.assertEqual(self.api.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_access_denied_not_retried(self):

        self.api.side_effect = (
            self.make_api_error(403)
        )

        self.assert_error_code(
            "provider_access_denied"
        )

        self.api.assert_called_once()

    def test_invalid_request_not_retried(self):

        self.api.side_effect = (
            self.make_api_error(400)
        )

        self.assert_error_code(
            "provider_request_failed"
        )

        self.api.assert_called_once()

    def test_unknown_exception_sanitized(self):

        self.api.side_effect = RuntimeError(
            "Synthetic sensitive credential"
        )

        error = self.assert_error_code(
            "provider_failed"
        )

        self.assertNotIn(
            "credential",
            str(error),
        )

        self.api.assert_called_once()

    @patch("rag.providers.gemini_provider.time.sleep")
    def test_rate_limiter_called_for_every_attempt(
        self,
        sleep,
    ):

        self.api.side_effect = [
            self.make_api_error(429),
            self.make_api_error(503),
            self.make_response(self.vector),
        ]

        result = self.provider.embed(
            "Test input"
        )

        self.assertEqual(result.attempts, 3)

        self.assertEqual(
            self.provider.rate_limiter.acquire.call_count,
            3,
        )

    def test_injected_client_not_closed(self):

        self.provider.close()

        self.client.close.assert_not_called()


if __name__ == "__main__":
    unittest.main()
