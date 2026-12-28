import unittest

from types import SimpleNamespace

from rag.ingestion.cost_accounting import (
    IndexingCostAccounting,
)


class TestIndexingCostAccounting(unittest.TestCase):

    def setUp(self):

        self.accounting = IndexingCostAccounting()

    def record(
        self,
        tokens,
        attempts=1,
        model="gemini-embedding-2",
    ):

        self.accounting.record(
            SimpleNamespace(
                provider="gemini",
                model=model,
                input_tokens=tokens,
                attempts=attempts,
            )
        )

        return self.accounting.summary()

    def test_no_embeddings(self):

        summary = self.accounting.summary()

        self.assertEqual(
            summary["status"],
            "no_usage",
        )

        self.assertEqual(
            summary["estimated_embedding_cost_usd"],
            0.0,
        )

        self.assertEqual(
            summary["total_input_tokens"],
            0,
        )

        self.assertTrue(
            summary["cost_complete"]
        )

    def test_single_embedding(self):

        summary = self.record(1000)

        self.assertEqual(
            summary["status"],
            "estimated",
        )

        self.assertEqual(
            summary["estimated_embedding_cost_usd"],
            0.0002,
        )

    def test_multiple_embeddings(self):

        self.record(1000)

        summary = self.record(2000)

        self.assertEqual(
            summary["embedding_requests"],
            2,
        )

        self.assertEqual(
            summary["total_input_tokens"],
            3000,
        )

        self.assertEqual(
            summary["estimated_embedding_cost_usd"],
            0.0006,
        )

    def test_unknown_usage(self):

        summary = self.record(None)

        self.assertEqual(
            summary["status"],
            "unknown",
        )

        self.assertIsNone(
            summary["estimated_embedding_cost_usd"]
        )

        self.assertIsNone(
            summary["total_input_tokens"]
        )

    def test_partial_usage(self):

        self.record(1000)

        summary = self.record(None)

        self.assertEqual(
            summary["status"],
            "partial",
        )

        self.assertEqual(
            summary["known_cost_usd"],
            0.0002,
        )

        self.assertIsNone(
            summary["estimated_embedding_cost_usd"]
        )

        self.assertEqual(
            summary["unknown_cost_requests"],
            1,
        )

    def test_retry_uncertainty(self):

        summary = self.record(
            1000,
            attempts=2,
        )

        self.assertFalse(
            summary["usage_complete"]
        )

        self.assertFalse(
            summary["cost_complete"]
        )

        self.assertIsNone(
            summary["estimated_embedding_cost_usd"]
        )

    def test_unknown_model(self):

        summary = self.record(
            1000,
            model="unknown",
        )

        self.assertTrue(
            summary["usage_complete"]
        )

        self.assertFalse(
            summary["cost_complete"]
        )

        self.assertEqual(
            summary["total_input_tokens"],
            1000,
        )

    def test_zero_tokens(self):

        summary = self.record(0)

        self.assertEqual(
            summary["status"],
            "estimated",
        )

        self.assertEqual(
            summary["estimated_embedding_cost_usd"],
            0.0,
        )

    def test_invalid_tokens(self):

        with self.assertRaises(ValueError):

            self.record(-1)

        self.assertEqual(
            self.accounting.requests,
            0,
        )

    def test_summary_does_not_modify_state(self):

        self.record(1000)

        self.assertEqual(
            self.accounting.summary(),
            self.accounting.summary(),
        )


if __name__ == "__main__":

    unittest.main()
