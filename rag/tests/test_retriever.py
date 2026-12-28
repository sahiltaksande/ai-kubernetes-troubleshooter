import unittest

from types import SimpleNamespace
from unittest.mock import Mock

from rag.configuration.embedding_settings import (
    EmbeddingSettings,
)

from rag.configuration.vector_store_settings import (
    VectorStoreSettings,
)

from rag.configuration.retrieval_settings import (
    RetrievalSettings,
)

from rag.ingestion.document_loader import (
    load_knowledge_base,
)

from rag.ingestion.chunker import chunk_documents

from rag.vector_store.payload import build_payload

from rag.retrieval.schemas import RetrievalFilters

from rag.retrieval.retriever import (
    RunbookRetriever,
    RetrievalError,
)


class TestRunbookRetriever(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.chunk = chunk_documents(
            load_knowledge_base()
        )[0]

    def setUp(self):

        self.store = Mock()

        self.store.embeddings = EmbeddingSettings()

        self.store.settings = VectorStoreSettings()

        self.store.collection_name = "test_runbooks"

        dimensions = self.store.embeddings.dimensions

        model = self.store.embeddings.model_id

        self.payload = build_payload(
            self.chunk,
            embedding_model=model,
            dimensions=dimensions,
        )

        self.provider = Mock()

        self.provider.embed.return_value = SimpleNamespace(
            provider="gemini",
            model=model,
            dimensions=dimensions,
            vector=tuple(
                [1.0] + [0.0] * (dimensions - 1)
            ),
            attempts=1,
            input_tokens=None,
            latency_ms=10.0,
        )

        self.point = SimpleNamespace(
            id=str(self.chunk.chunk_id),
            payload=self.payload,
            score=0.85,
        )

        self.store.client.query_points.return_value = (
            SimpleNamespace(points=[self.point])
        )

        self.retriever = RunbookRetriever(
            store=self.store,
            provider=self.provider,
            settings=RetrievalSettings(),
        )

    def test_successful_retrieval(self):

        result = self.retriever.retrieve(
            "Container image failure"
        )

        self.assertEqual(result.status, "completed")
        self.assertEqual(len(result.chunks), 1)
        self.assertEqual(result.chunks[0].score, 0.85)

        self.provider.embed.assert_called_once()

    def test_empty_query_rejected(self):

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("   ")

        self.provider.embed.assert_not_called()

    def test_non_string_query_rejected(self):

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve(123)

        self.provider.embed.assert_not_called()

    def test_oversized_query_rejected(self):

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("x" * 4001)

        self.provider.embed.assert_not_called()

    def test_invalid_top_k_rejected(self):

        for value in (0, -1, 21, True, 1.5):

            with self.subTest(value=value):

                with self.assertRaises(RetrievalError):
                    self.retriever.retrieve(
                        "Test query",
                        top_k=value,
                    )

        self.provider.embed.assert_not_called()

    def test_invalid_threshold_rejected(self):

        for value in (
            -0.1,
            1.1,
            True,
            float("nan"),
            float("inf"),
            "0.5",
        ):

            with self.subTest(value=value):

                with self.assertRaises(RetrievalError):
                    self.retriever.retrieve(
                        "Test query",
                        score_threshold=value,
                    )

        self.provider.embed.assert_not_called()

    def test_invalid_filters_rejected(self):

        with self.assertRaises(RetrievalError):

            self.retriever.retrieve(
                "Test query",
                filters={"category": "kubernetes"},
            )

        self.provider.embed.assert_not_called()

    def test_metadata_filter_construction(self):

        filters = RetrievalFilters(
            category="kubernetes",
            incident_type="oom_killed",
            severity="critical",
        )

        query_filter = self.retriever.build_filter(
            filters
        )

        conditions = {
            item.key: item.match.value
            for item in query_filter.must
        }

        self.assertEqual(len(conditions), 9)

        self.assertEqual(
            conditions["incident_type"],
            "oom_killed",
        )

        self.assertEqual(
            conditions["category"],
            "kubernetes",
        )

        self.assertEqual(
            conditions["severity"],
            "critical",
        )

        self.assertEqual(
            conditions["embedding_model"],
            self.store.embeddings.model_id,
        )

    def test_top_k_forwarded(self):

        self.retriever.retrieve(
            "Test query",
            top_k=3,
        )

        arguments = (
            self.store.client.query_points
            .call_args.kwargs
        )

        self.assertEqual(arguments["limit"], 3)

    def test_threshold_forwarded(self):

        self.retriever.retrieve(
            "Test query",
            score_threshold=0.75,
        )

        arguments = (
            self.store.client.query_points
            .call_args.kwargs
        )

        self.assertEqual(
            arguments["score_threshold"],
            0.75,
        )

    def test_no_results(self):

        self.store.client.query_points.return_value = (
            SimpleNamespace(points=[])
        )

        result = self.retriever.retrieve("Test query")

        self.assertEqual(result.status, "no_results")
        self.assertEqual(result.chunks, [])
        self.assertEqual(
            result.metrics.returned_chunks,
            0,
        )

    def test_incompatible_embedding_model(self):

        self.provider.embed.return_value.model = (
            "wrong-model"
        )

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("Test query")

        self.store.client.query_points.assert_not_called()

    def test_incompatible_dimensions(self):

        self.provider.embed.return_value.dimensions = 128

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("Test query")

        self.store.client.query_points.assert_not_called()

    def test_zero_vector_rejected(self):

        self.provider.embed.return_value.vector = (
            (0.0,) * self.store.embeddings.dimensions
        )

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("Test query")

        self.store.client.query_points.assert_not_called()

    def test_non_finite_vector_rejected(self):

        dimensions = self.store.embeddings.dimensions

        self.provider.embed.return_value.vector = (
            (float("nan"),) + (0.0,) * (dimensions - 1)
        )

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("Test query")

        self.store.client.query_points.assert_not_called()

    def test_search_failure_sanitized(self):

        self.store.client.query_points.side_effect = (
            RuntimeError("sensitive internal details")
        )

        with self.assertRaises(RetrievalError) as error:

            self.retriever.retrieve("Test query")

        self.assertNotIn(
            "sensitive internal details",
            str(error.exception),
        )

    def test_chunk_identity_mismatch(self):

        self.point.id = "incorrect-id"

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("Test query")

    def test_invalid_score_rejected(self):

        self.point.score = 2.0

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("Test query")

    def test_missing_payload_rejected(self):

        self.point.payload = {}

        with self.assertRaises(RetrievalError):
            self.retriever.retrieve("Test query")

    def test_retrieval_metrics(self):

        self.provider.embed.return_value.attempts = 2

        result = self.retriever.retrieve("Test query")

        self.assertEqual(
            result.metrics.embedding_requests,
            1,
        )

        self.assertEqual(
            result.metrics.embedding_api_attempts,
            2,
        )

        self.assertEqual(
            result.metrics.returned_chunks,
            1,
        )

        self.assertGreaterEqual(
            result.metrics.total_latency_ms,
            0,
        )


if __name__ == "__main__":

    unittest.main()
