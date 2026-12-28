import unittest

from types import SimpleNamespace

from rag.providers.embedding_cost import (
    estimate_embedding_cost,
)

from rag.providers.embedding_usage import (
    extract_embedding_input_tokens,
)


class TestEmbeddingCost(unittest.TestCase):

    def estimate(
        self,
        tokens=1000,
        attempts=1,
        provider="gemini",
        model="gemini-embedding-2",
    ):

        return estimate_embedding_cost(
            provider=provider,
            model=model,
            input_tokens=tokens,
            attempts=attempts,
        )

    def test_known_cost(self):

        self.assertEqual(
            self.estimate(),
            0.0002,
        )

    def test_large_token_count(self):

        self.assertEqual(
            self.estimate(tokens=1_000_000),
            0.20,
        )

    def test_zero_tokens(self):

        self.assertEqual(
            self.estimate(tokens=0),
            0.0,
        )

    def test_missing_usage(self):

        self.assertIsNone(
            self.estimate(tokens=None)
        )

    def test_unknown_provider(self):

        self.assertIsNone(
            self.estimate(provider="unknown")
        )

    def test_unknown_model(self):

        self.assertIsNone(
            self.estimate(model="unknown")
        )

    def test_retry_cost_unknown(self):

        self.assertIsNone(
            self.estimate(attempts=2)
        )

    def test_zero_attempts(self):

        self.assertIsNone(
            self.estimate(attempts=0)
        )

    def test_boolean_attempts(self):

        self.assertIsNone(
            self.estimate(attempts=True)
        )

    def test_negative_tokens(self):

        with self.assertRaises(ValueError):

            self.estimate(tokens=-1)

    def test_boolean_tokens(self):

        with self.assertRaises(ValueError):

            self.estimate(tokens=True)

    def test_fractional_tokens(self):

        with self.assertRaises(ValueError):

            self.estimate(tokens=1.5)

    def test_string_tokens(self):

        with self.assertRaises(ValueError):

            self.estimate(tokens="1000")


class TestEmbeddingUsage(unittest.TestCase):

    def response(self, tokens):

        return SimpleNamespace(
            usage_metadata=SimpleNamespace(
                prompt_token_count=tokens
            )
        )

    def test_valid_usage(self):

        self.assertEqual(
            extract_embedding_input_tokens(
                self.response(1000)
            ),
            1000,
        )

    def test_zero_usage(self):

        self.assertEqual(
            extract_embedding_input_tokens(
                self.response(0)
            ),
            0,
        )

    def test_missing_metadata(self):

        self.assertIsNone(
            extract_embedding_input_tokens(
                SimpleNamespace()
            )
        )

    def test_null_metadata(self):

        self.assertIsNone(
            extract_embedding_input_tokens(
                SimpleNamespace(
                    usage_metadata=None
                )
            )
        )

    def test_missing_tokens(self):

        self.assertIsNone(
            extract_embedding_input_tokens(
                self.response(None)
            )
        )

    def test_negative_tokens(self):

        self.assertIsNone(
            extract_embedding_input_tokens(
                self.response(-1)
            )
        )

    def test_boolean_tokens(self):

        self.assertIsNone(
            extract_embedding_input_tokens(
                self.response(True)
            )
        )

    def test_fractional_tokens(self):

        self.assertIsNone(
            extract_embedding_input_tokens(
                self.response(1.5)
            )
        )

    def test_string_tokens(self):

        self.assertIsNone(
            extract_embedding_input_tokens(
                self.response("1000")
            )
        )


if __name__ == "__main__":

    unittest.main()
