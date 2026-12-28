import hashlib
import unittest

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock

from rag.ingestion.document_loader import (
    load_knowledge_base,
)

from rag.ingestion.chunker import (
    chunk_documents,
)

from rag.ingestion.indexer import (
    RunbookIndexer,
    IndexingError,
)

from rag.configuration.embedding_settings import (
    EmbeddingSettings,
)

from rag.configuration.vector_store_settings import (
    VectorStoreSettings,
)


class FakeVectorStore:

    def __init__(self):

        self.embeddings = EmbeddingSettings()

        self.settings = VectorStoreSettings()

        self.points = {}

        self.upsert_calls = 0

        self.update_calls = 0

        self.delete_calls = 0

    def ensure_collection(self):

        return {}

    def ensure_payload_indexes(self):

        return {}

    def list_existing_points(self):

        return deepcopy(self.points)

    def upsert_points(self, points):

        self.upsert_calls += 1

        for point in points:

            self.points[str(point.id)] = deepcopy(
                point.payload
            )

    def update_payload(self, point_id, payload):

        self.update_calls += 1

        self.points[point_id] = deepcopy(payload)

    def delete_points(self, point_ids):

        self.delete_calls += 1

        for point_id in point_ids:

            self.points.pop(point_id, None)

    def count_points(self):

        return len(self.points)


class TestRunbookIndexer(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.chunks = chunk_documents(
            load_knowledge_base()
        )

    def setUp(self):

        self.store = FakeVectorStore()

        self.provider = Mock()

        self.embedding = SimpleNamespace(
            provider="gemini",
            model=self.store.embeddings.model_id,
            dimensions=768,
            vector=tuple([1.0] + [0.0] * 767),
            attempts=1,
            input_tokens=None,
            latency_ms=10.0,
        )

        self.provider.embed.return_value = (
            self.embedding
        )

        self.indexer = RunbookIndexer(
            store=self.store,
            provider=self.provider,
        )

    def changed_chunk(self, chunk):

        text = (
            chunk.embedding_text
            + "\nUpdated diagnostic guidance."
        )

        return chunk.model_copy(
            update={
                "embedding_text": text,
                "content": (
                    chunk.content
                    + "\nUpdated diagnostic guidance."
                ),
                "content_hash": hashlib.sha256(
                    text.encode("utf-8")
                ).hexdigest(),
            }
        )

    def test_initial_indexing(self):

        result = self.indexer.execute(
            self.chunks
        )

        self.assertEqual(
            result["status"],
            "completed",
        )

        self.assertEqual(
            result["embeddings_generated"],
            90,
        )

        self.assertEqual(
            result["final_points"],
            90,
        )

        self.assertEqual(
            self.provider.embed.call_count,
            90,
        )

    def test_batch_upserts(self):

        result = self.indexer.execute(
            self.chunks[:25]
        )

        self.assertEqual(
            result["upsert_batches"],
            3,
        )

        self.assertEqual(
            self.store.upsert_calls,
            3,
        )

    def test_unchanged_reindex(self):

        self.indexer.execute(self.chunks)

        self.provider.reset_mock()

        result = self.indexer.execute(
            self.chunks
        )

        self.provider.embed.assert_not_called()

        self.assertEqual(
            result["unchanged_chunks"],
            90,
        )

        self.assertEqual(
            result["embedding_reduction_percent"],
            100.0,
        )

        self.assertEqual(
            result["points_upserted"],
            0,
        )

    def test_single_changed_chunk(self):

        chunks = self.chunks[:3]

        self.indexer.execute(chunks)

        self.provider.reset_mock()

        updated = [
            self.changed_chunk(chunks[0]),
            *chunks[1:],
        ]

        result = self.indexer.execute(updated)

        self.assertEqual(
            result["changed_chunks"],
            1,
        )

        self.assertEqual(
            result["embeddings_generated"],
            1,
        )

        self.assertEqual(
            self.provider.embed.call_count,
            1,
        )

    def test_metadata_only_update(self):

        chunk = self.chunks[0]

        self.indexer.execute([chunk])

        self.provider.reset_mock()

        metadata = chunk.metadata.model_copy(
            update={"version": "1.0.1"}
        )

        updated = chunk.model_copy(
            update={"metadata": metadata}
        )

        result = self.indexer.execute(
            [updated]
        )

        self.provider.embed.assert_not_called()

        self.assertEqual(
            result["payloads_updated"],
            1,
        )

        self.assertEqual(
            self.store.update_calls,
            1,
        )

    def test_stale_deletion_requires_approval(self):

        self.indexer.execute(
            self.chunks[:3]
        )

        self.provider.reset_mock()

        with self.assertRaises(IndexingError):

            self.indexer.execute(
                self.chunks[:2]
            )

        self.provider.embed.assert_not_called()

        self.assertEqual(
            self.store.count_points(),
            3,
        )

        self.assertEqual(
            self.store.delete_calls,
            0,
        )

    def test_approved_stale_deletion(self):

        self.indexer.execute(
            self.chunks[:3]
        )

        self.provider.reset_mock()

        result = self.indexer.execute(
            self.chunks[:2],
            allow_stale_deletion=True,
        )

        self.provider.embed.assert_not_called()

        self.assertEqual(
            result["points_deleted"],
            1,
        )

        self.assertEqual(
            result["final_points"],
            2,
        )

    def test_empty_corpus_rejected(self):

        with self.assertRaises(IndexingError):

            self.indexer.execute([])

        self.provider.embed.assert_not_called()

    def test_invalid_fingerprint_rejected(self):

        chunk = self.chunks[0].model_copy(
            update={
                "content_hash": "0" * 64,
            }
        )

        with self.assertRaises(IndexingError):

            self.indexer.execute([chunk])

        self.provider.embed.assert_not_called()

    def test_incompatible_embedding_model(self):

        self.embedding.model = "different-model"

        with self.assertRaises(IndexingError):

            self.indexer.execute(
                self.chunks[:1]
            )

        self.assertEqual(
            self.store.count_points(),
            0,
        )

    def test_incompatible_embedding_dimensions(self):

        self.embedding.dimensions = 512

        with self.assertRaises(IndexingError):

            self.indexer.execute(
                self.chunks[:1]
            )

        self.assertEqual(
            self.store.count_points(),
            0,
        )

    def test_resume_after_partial_failure(self):

        chunks = self.chunks[:25]

        self.provider.embed.side_effect = (
            [self.embedding] * 10
            + [RuntimeError("Simulated failure")]
        )

        with self.assertRaises(RuntimeError):

            self.indexer.execute(chunks)

        self.assertEqual(
            self.store.count_points(),
            10,
        )

        self.provider.reset_mock()

        self.provider.embed.side_effect = None

        result = self.indexer.execute(chunks)

        self.assertEqual(
            result["unchanged_chunks"],
            10,
        )

        self.assertEqual(
            result["embeddings_generated"],
            15,
        )

        self.assertEqual(
            result["final_points"],
            25,
        )

    def test_failed_embedding_prevents_stale_deletion(self):

        chunks = self.chunks[:3]

        self.indexer.execute(chunks)

        updated = [
            self.changed_chunk(chunks[0]),
            chunks[1],
        ]

        self.provider.embed.side_effect = (
            RuntimeError("Simulated failure")
        )

        with self.assertRaises(RuntimeError):

            self.indexer.execute(
                updated,
                allow_stale_deletion=True,
            )

        self.assertEqual(
            self.store.delete_calls,
            0,
        )

        self.assertEqual(
            self.store.count_points(),
            3,
        )

    def test_failed_upsert_prevents_stale_deletion(self):

        chunks = self.chunks[:3]

        self.indexer.execute(chunks)

        updated = [
            self.changed_chunk(chunks[0]),
            chunks[1],
        ]

        self.store.upsert_points = Mock(
            side_effect=RuntimeError(
                "Simulated database failure"
            )
        )

        with self.assertRaises(RuntimeError):

            self.indexer.execute(
                updated,
                allow_stale_deletion=True,
            )

        self.assertEqual(
            self.store.delete_calls,
            0,
        )

    def test_embedding_attempt_accounting(self):

        self.embedding.attempts = 2

        result = self.indexer.execute(
            self.chunks[:3]
        )

        self.assertEqual(
            result["embeddings_generated"],
            3,
        )

        self.assertEqual(
            result["embedding_api_attempts"],
            6,
        )

    def test_progress_reporting(self):

        progress = Mock()

        self.indexer.execute(
            self.chunks[:2],
            progress=progress,
        )

        self.assertTrue(progress.called)

        self.assertEqual(
            progress.call_count,
            4,
        )

    def test_failed_verification_prevents_deletion(self):

        chunks = self.chunks[:3]

        self.indexer.execute(chunks)

        updated = [
            self.changed_chunk(chunks[0]),
            chunks[1],
        ]

        self.store.upsert_points = Mock()

        with self.assertRaises(IndexingError):

            self.indexer.execute(
                updated,
                allow_stale_deletion=True,
            )

        self.assertEqual(
            self.store.delete_calls,
            0,
        )


if __name__ == "__main__":

    unittest.main()
