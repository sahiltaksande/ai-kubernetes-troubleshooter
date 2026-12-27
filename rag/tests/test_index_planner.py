import hashlib
import unittest

from rag.ingestion.document_loader import (
    load_knowledge_base,
)

from rag.ingestion.chunker import (
    chunk_documents,
)

from rag.ingestion.index_planner import (
    build_index_plan,
)

from rag.vector_store.payload import (
    build_payload,
)


class TestIndexPlanner(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.chunks = chunk_documents(
            load_knowledge_base()
        )

        cls.model = "gemini-embedding-2"

        cls.dimensions = 768

    def payload(self, chunk):

        return build_payload(
            chunk,
            embedding_model=self.model,
            dimensions=self.dimensions,
        )

    def existing(self, chunks):

        return {
            str(chunk.chunk_id): self.payload(chunk)
            for chunk in chunks
        }

    def plan(self, chunks, existing):

        return build_index_plan(
            chunks,
            existing,
            embedding_model=self.model,
            dimensions=self.dimensions,
        )

    def test_initial_indexing(self):

        plan = self.plan(self.chunks, {})

        self.assertEqual(len(plan.new), 90)

        self.assertEqual(
            plan.summary()["required_embeddings"],
            90,
        )

    def test_unchanged_corpus(self):

        plan = self.plan(
            self.chunks,
            self.existing(self.chunks),
        )

        self.assertEqual(
            len(plan.unchanged),
            90,
        )

        self.assertEqual(
            plan.summary()["required_embeddings"],
            0,
        )

        self.assertEqual(len(plan.stale), 0)

    def test_single_new_chunk(self):

        existing = self.existing(
            self.chunks[:-1]
        )

        plan = self.plan(
            self.chunks,
            existing,
        )

        self.assertEqual(len(plan.new), 1)

        self.assertEqual(
            len(plan.unchanged),
            89,
        )

    def test_changed_content(self):

        chunk = self.chunks[0]

        text = (
            chunk.embedding_text
            + "\nAdditional diagnostic guidance."
        )

        updated = chunk.model_copy(
            update={
                "embedding_text": text,
                "content": (
                    chunk.content
                    + "\nAdditional diagnostic guidance."
                ),
                "content_hash": hashlib.sha256(
                    text.encode("utf-8")
                ).hexdigest(),
            }
        )

        plan = self.plan(
            [updated],
            self.existing([chunk]),
        )

        self.assertEqual(len(plan.changed), 1)

        self.assertEqual(len(plan.new), 0)

        self.assertEqual(
            plan.summary()["required_embeddings"],
            1,
        )

    def test_metadata_only_change(self):

        chunk = self.chunks[0]

        metadata = chunk.metadata.model_copy(
            update={"version": "1.0.1"}
        )

        updated = chunk.model_copy(
            update={"metadata": metadata}
        )

        plan = self.plan(
            [updated],
            self.existing([chunk]),
        )

        self.assertEqual(
            len(plan.metadata_only),
            1,
        )

        self.assertEqual(
            plan.summary()["required_embeddings"],
            0,
        )

    def test_document_hash_only_change(self):

        chunk = self.chunks[0]

        updated = chunk.model_copy(
            update={
                "document_hash": hashlib.sha256(
                    b"updated document"
                ).hexdigest()
            }
        )

        plan = self.plan(
            [updated],
            self.existing([chunk]),
        )

        self.assertEqual(
            len(plan.metadata_only),
            1,
        )

        self.assertEqual(
            plan.summary()["required_embeddings"],
            0,
        )

    def test_stale_point_detection(self):

        existing = self.existing(
            self.chunks
        )

        plan = self.plan(
            self.chunks[:-1],
            existing,
        )

        self.assertEqual(len(plan.stale), 1)

        self.assertEqual(
            plan.stale[0],
            str(self.chunks[-1].chunk_id),
        )

        self.assertEqual(
            plan.summary()["required_embeddings"],
            0,
        )

    def test_empty_corpus_rejected(self):

        with self.assertRaises(ValueError):

            self.plan(
                [],
                self.existing(self.chunks),
            )

    def test_duplicate_chunks_rejected(self):

        chunk = self.chunks[0]

        with self.assertRaises(ValueError):

            self.plan(
                [chunk, chunk],
                {},
            )

    def test_payload_identity(self):

        chunk = self.chunks[0]

        payload = self.payload(chunk)

        self.assertEqual(
            payload["chunk_id"],
            str(chunk.chunk_id),
        )

        self.assertEqual(
            payload["runbook_id"],
            chunk.metadata.id,
        )

    def test_payload_embedding_configuration(self):

        payload = self.payload(
            self.chunks[0]
        )

        self.assertEqual(
            payload["embedding_model"],
            self.model,
        )

        self.assertEqual(
            payload["embedding_dimensions"],
            768,
        )

        self.assertEqual(
            payload["embedding_provider"],
            "gemini",
        )

    def test_payload_preserves_safety_policy(self):

        payload = self.payload(
            self.chunks[0]
        )

        self.assertTrue(
            payload["approval_required"]
        )

        self.assertTrue(
            payload["diagnostic_tools"]
        )

    def test_payload_preserves_source(self):

        chunk = self.chunks[0]

        payload = self.payload(chunk)

        self.assertEqual(
            payload["source"],
            chunk.source,
        )

        self.assertEqual(
            payload["section"],
            chunk.section,
        )

        self.assertEqual(
            payload["content"],
            chunk.content,
        )

    def test_payload_preserves_fingerprints(self):

        chunk = self.chunks[0]

        payload = self.payload(chunk)

        self.assertEqual(
            payload["content_hash"],
            chunk.content_hash,
        )

        self.assertEqual(
            payload["document_hash"],
            chunk.document_hash,
        )

    def test_planning_is_deterministic(self):

        existing = self.existing(
            self.chunks[:-5]
        )

        first = self.plan(
            self.chunks,
            existing,
        )

        second = self.plan(
            self.chunks,
            existing,
        )

        self.assertEqual(first, second)


if __name__ == "__main__":

    unittest.main()
