import hashlib
import unittest
from collections import Counter

from rag.configuration.chunking_settings import (
    ChunkingSettings,
)

from rag.ingestion.chunker import (
    ChunkingError,
    split_sections,
    split_large_section,
    chunk_document,
    chunk_documents,
)

from rag.ingestion.document_loader import (
    REQUIRED_SECTIONS,
    load_knowledge_base,
)

from rag.ingestion.registry_validator import (
    validate_knowledge_base_registries,
)


class TestChunker(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.documents = load_knowledge_base()

        cls.document = cls.documents[0]

        cls.chunks = chunk_documents(
            cls.documents
        )

    def test_actual_knowledge_base(self):

        self.assertEqual(
            len(self.documents),
            10,
        )

        self.assertEqual(
            len(self.chunks),
            90,
        )

    def test_registry_validation_before_chunking(self):

        result = validate_knowledge_base_registries(
            self.documents
        )

        self.assertEqual(
            result["status"],
            "passed",
        )

    def test_unique_chunk_ids(self):

        identifiers = {
            chunk.chunk_id
            for chunk in self.chunks
        }

        self.assertEqual(
            len(identifiers),
            len(self.chunks),
        )

    def test_nine_chunks_per_document(self):

        counts = Counter(
            chunk.metadata.id
            for chunk in self.chunks
        )

        for document in self.documents:

            self.assertEqual(
                counts[document.metadata.id],
                9,
            )

    def test_required_sections_preserved(self):

        for document in self.documents:

            sections = {
                chunk.section
                for chunk in self.chunks
                if chunk.metadata.id
                == document.metadata.id
            }

            self.assertEqual(
                sections,
                set(REQUIRED_SECTIONS),
            )

    def test_deterministic_chunk_ids(self):

        first = chunk_document(
            self.document
        )

        second = chunk_document(
            self.document
        )

        self.assertEqual(
            [chunk.chunk_id for chunk in first],
            [chunk.chunk_id for chunk in second],
        )

    def test_deterministic_content_hashes(self):

        first = chunk_document(
            self.document
        )

        second = chunk_document(
            self.document
        )

        self.assertEqual(
            [chunk.content_hash for chunk in first],
            [chunk.content_hash for chunk in second],
        )

    def test_deterministic_document_order(self):

        reversed_chunks = chunk_documents(
            list(reversed(self.documents))
        )

        self.assertEqual(
            [chunk.chunk_id for chunk in self.chunks],
            [chunk.chunk_id for chunk in reversed_chunks],
        )

    def test_metadata_preserved(self):

        chunks = chunk_document(
            self.document
        )

        for chunk in chunks:

            self.assertEqual(
                chunk.metadata,
                self.document.metadata,
            )

    def test_source_preserved(self):

        for chunk in chunk_document(self.document):

            self.assertEqual(
                chunk.source,
                self.document.source,
            )

    def test_document_hash_preserved(self):

        for chunk in chunk_document(self.document):

            self.assertEqual(
                chunk.document_hash,
                self.document.content_hash,
            )

    def test_embedding_hash_matches_input(self):

        for chunk in self.chunks:

            expected = hashlib.sha256(
                chunk.embedding_text.encode("utf-8")
            ).hexdigest()

            self.assertEqual(
                chunk.content_hash,
                expected,
            )

    def test_embedding_context_preserved(self):

        for chunk in self.chunks:

            self.assertIn(
                chunk.metadata.title,
                chunk.embedding_text,
            )

            self.assertIn(
                chunk.section,
                chunk.embedding_text,
            )

            self.assertIn(
                chunk.metadata.incident_type,
                chunk.embedding_text,
            )

            self.assertIn(
                chunk.content,
                chunk.embedding_text,
            )

    def test_nonempty_chunks(self):

        for chunk in self.chunks:

            self.assertTrue(
                chunk.content.strip()
            )

    def test_chunk_size_limit(self):

        settings = ChunkingSettings(
            max_chunk_chars=200
        )

        chunks = chunk_document(
            self.document,
            settings,
        )

        self.assertGreater(
            len(chunks),
            9,
        )

        for chunk in chunks:

            self.assertLessEqual(
                len(chunk.content),
                200,
            )

    def test_original_section_content_preserved(self):

        sections = dict(
            split_sections(
                self.document.content
            )
        )

        chunks = chunk_document(
            self.document
        )

        for chunk in chunks:

            self.assertEqual(
                chunk.content,
                sections[chunk.section],
            )

    def test_large_section_content_coverage(self):

        content = " ".join(
            f"word{i}"
            for i in range(500)
        )

        parts = split_large_section(
            content,
            200,
        )

        self.assertGreater(
            len(parts),
            1,
        )

        self.assertEqual(
            " ".join(parts).split(),
            content.split(),
        )

        for part in parts:

            self.assertLessEqual(
                len(part),
                200,
            )

    def test_paragraph_boundary_preferred(self):

        first = "a" * 120
        second = "b" * 120

        content = first + "\n\n" + second

        parts = split_large_section(
            content,
            200,
        )

        self.assertEqual(
            parts,
            [first, second],
        )

    def test_unbroken_content_split(self):

        content = "x" * 501

        parts = split_large_section(
            content,
            200,
        )

        self.assertEqual(
            "".join(parts),
            content,
        )

        self.assertEqual(
            [len(part) for part in parts],
            [200, 200, 101],
        )

    def test_empty_section_rejected(self):

        content = "\n".join(
            f"## {section}\n"
            for section in REQUIRED_SECTIONS
        )

        with self.assertRaises(ChunkingError):

            split_sections(content)

    def test_missing_sections_rejected(self):

        with self.assertRaises(ChunkingError):

            split_sections(
                "## Overview\nTest guidance."
            )

    def test_duplicate_sections_rejected(self):

        content = (
            self.document.content
            + "\n## Overview\nDuplicate."
        )

        with self.assertRaises(ChunkingError):

            split_sections(content)

    def test_duplicate_documents_rejected(self):

        with self.assertRaises(ChunkingError):

            chunk_documents([
                self.document,
                self.document,
            ])

    def test_empty_document_collection_rejected(self):

        with self.assertRaises(ChunkingError):

            chunk_documents([])

    def test_invalid_chunk_settings_rejected(self):

        for value in (0, -1, 199, 10001, True):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    ChunkingSettings(
                        max_chunk_chars=value
                    )

    def test_invalid_split_size_rejected(self):

        with self.assertRaises(ChunkingError):

            split_large_section(
                "Test content",
                0,
            )

    def test_content_change_updates_hash(self):

        updated_document = self.document.model_copy(
            update={
                "content": (
                    self.document.content
                    + "\nAdditional operational guidance."
                )
            }
        )

        original = chunk_document(
            self.document
        )

        updated = chunk_document(
            updated_document
        )

        self.assertEqual(
            original[-1].chunk_id,
            updated[-1].chunk_id,
        )

        self.assertNotEqual(
            original[-1].content_hash,
            updated[-1].content_hash,
        )


if __name__ == "__main__":
    unittest.main()
