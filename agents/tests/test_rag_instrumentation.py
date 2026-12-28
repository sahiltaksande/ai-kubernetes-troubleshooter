import unittest

from types import SimpleNamespace
from unittest.mock import Mock, patch

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.trace import StatusCode

from agents.observability.rag_instrumentation import (
    TracedEmbeddingProvider,
    TracedVectorClient,
    TracedVectorStore,
)


class TestRAGInstrumentation(unittest.TestCase):

    def setUp(self):

        self.exporter = InMemorySpanExporter()

        self.provider = TracerProvider(
            shutdown_on_exit=False
        )

        self.provider.add_span_processor(
            SimpleSpanProcessor(self.exporter)
        )

        tracer = self.provider.get_tracer(
            "test-rag-instrumentation"
        )

        tracer_patch = patch(
            "agents.observability.instrumentation.get_tracer",
            return_value=tracer,
        )

        tracer_patch.start()

        self.addCleanup(self.provider.shutdown)
        self.addCleanup(tracer_patch.stop)

    def get_span(self):

        spans = self.exporter.get_finished_spans()

        self.assertEqual(len(spans), 1)

        return spans[0]

    def test_embedding_metadata_only(self):

        provider = Mock()

        result = SimpleNamespace(
            model="test-embedding-model",
            input_tokens=20,
            dimensions=3,
            input_characters=80,
            attempts=1,
            latency_ms=15.0,
            vector=[0.1, 0.2, 0.3],
        )

        provider.embed.return_value = result

        traced = TracedEmbeddingProvider(provider)

        actual = traced.embed(
            "SENSITIVE_EMBEDDING_INPUT"
        )

        self.assertIs(actual, result)

        provider.embed.assert_called_once_with(
            "SENSITIVE_EMBEDDING_INPUT"
        )

        span = self.get_span()

        self.assertEqual(span.name, "rag.embedding")

        self.assertEqual(
            span.attributes["sre.embedding.dimensions"],
            3
        )

        self.assertEqual(
            span.status.status_code,
            StatusCode.OK
        )

        self.assertNotIn(
            "SENSITIVE_EMBEDDING_INPUT",
            span.to_json()
        )

    def test_embedding_metadata_failure_isolated(self):

        provider = Mock()

        result = object()

        provider.embed.return_value = result

        traced = TracedEmbeddingProvider(provider)

        self.assertIs(
            traced.embed("test query"),
            result
        )

        self.assertEqual(
            self.get_span().status.status_code,
            StatusCode.OK
        )

    def test_embedding_exception_preserved(self):

        provider = Mock()

        original = RuntimeError(
            "SENSITIVE_PROVIDER_ERROR"
        )

        provider.embed.side_effect = original

        traced = TracedEmbeddingProvider(provider)

        with self.assertRaises(RuntimeError) as caught:

            traced.embed("test query")

        self.assertIs(caught.exception, original)

        span = self.get_span()

        self.assertEqual(
            span.status.status_code,
            StatusCode.ERROR
        )

        self.assertNotIn(
            "SENSITIVE_PROVIDER_ERROR",
            span.to_json()
        )

    def test_vector_search_metadata_only(self):

        client = Mock()

        result = SimpleNamespace(
            points=[
                {"payload": "SENSITIVE_RUNBOOK"}
            ]
        )

        client.query_points.return_value = result

        traced = TracedVectorClient(client)

        actual = traced.query_points(
            query=[0.1, 0.2, 0.3],
            limit=7,
            score_threshold=0.6,
        )

        self.assertIs(actual, result)

        span = self.get_span()

        self.assertEqual(
            span.attributes["sre.rag.returned_points"],
            1
        )

        self.assertEqual(
            span.attributes["sre.rag.requested_top_k"],
            7
        )

        self.assertNotIn(
            "SENSITIVE_RUNBOOK",
            span.to_json()
        )

    def test_vector_metadata_failure_isolated(self):

        client = Mock()

        result = object()

        client.query_points.return_value = result

        traced = TracedVectorClient(client)

        self.assertIs(
            traced.query_points(limit=7),
            result
        )

        self.assertEqual(
            self.get_span().status.status_code,
            StatusCode.OK
        )

    def test_collection_metadata(self):

        store = Mock()

        result = {
            "dimensions": 768,
            "points_count": 90,
            "collection": "SENSITIVE_COLLECTION_NAME",
        }

        store.ensure_collection.return_value = result

        traced = TracedVectorStore(store)

        self.assertIs(
            traced.ensure_collection(),
            result
        )

        span = self.get_span()

        self.assertEqual(
            span.attributes[
                "sre.rag.collection_dimensions"
            ],
            768
        )

        self.assertEqual(
            span.attributes[
                "sre.rag.collection_points"
            ],
            90
        )

        self.assertNotIn(
            "SENSITIVE_COLLECTION_NAME",
            span.to_json()
        )

    def test_collection_metadata_failure_isolated(self):

        store = Mock()

        result = object()

        store.ensure_collection.return_value = result

        traced = TracedVectorStore(store)

        self.assertIs(
            traced.ensure_collection(),
            result
        )

        self.assertEqual(
            self.get_span().status.status_code,
            StatusCode.OK
        )


if __name__ == "__main__":
    unittest.main()
