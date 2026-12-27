import unittest

from unittest.mock import patch

from rag.configuration.embedding_settings import (
    EmbeddingSettings,
)

from rag.providers.rate_limiter import (
    RequestRateLimiter,
)


class TestEmbeddingSettings(unittest.TestCase):

    def test_default_configuration(self):

        settings = EmbeddingSettings()

        self.assertEqual(
            settings.model_id,
            "gemini-embedding-2",
        )

        self.assertEqual(settings.dimensions, 768)

        self.assertEqual(
            settings.requests_per_minute,
            30,
        )

    def test_empty_model_rejected(self):

        with self.assertRaises(ValueError):

            EmbeddingSettings(model_id=" ")

    def test_invalid_dimensions_rejected(self):

        for value in (0, 127, 3073):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    EmbeddingSettings(
                        dimensions=value
                    )

    def test_invalid_timeout_rejected(self):

        with self.assertRaises(ValueError):

            EmbeddingSettings(
                timeout_seconds=0
            )

    def test_invalid_input_limit_rejected(self):

        with self.assertRaises(ValueError):

            EmbeddingSettings(
                max_input_chars=100
            )

    def test_invalid_request_rate_rejected(self):

        with self.assertRaises(ValueError):

            EmbeddingSettings(
                requests_per_minute=0
            )

    def test_invalid_retry_limit_rejected(self):

        with self.assertRaises(ValueError):

            EmbeddingSettings(
                max_attempts=6
            )


class TestRequestRateLimiter(unittest.TestCase):

    def test_interval_calculation(self):

        limiter = RequestRateLimiter(30)

        self.assertEqual(
            limiter.interval,
            2.0,
        )

    def test_invalid_rate_rejected(self):

        with self.assertRaises(ValueError):

            RequestRateLimiter(0)

    @patch("rag.providers.rate_limiter.time.sleep")
    @patch("rag.providers.rate_limiter.time.monotonic")
    def test_first_request_no_wait(
        self,
        monotonic,
        sleep,
    ):

        monotonic.return_value = 100.0

        limiter = RequestRateLimiter(30)

        limiter.acquire()

        sleep.assert_not_called()

        self.assertEqual(
            limiter.next_allowed,
            102.0,
        )

    @patch("rag.providers.rate_limiter.time.sleep")
    @patch("rag.providers.rate_limiter.time.monotonic")
    def test_subsequent_request_waits(
        self,
        monotonic,
        sleep,
    ):

        monotonic.side_effect = [
            100.0,
            100.0,
            100.5,
            102.0,
        ]

        limiter = RequestRateLimiter(30)

        limiter.acquire()
        limiter.acquire()

        sleep.assert_called_once_with(1.5)

        self.assertEqual(
            limiter.next_allowed,
            104.0,
        )


if __name__ == "__main__":
    unittest.main()
