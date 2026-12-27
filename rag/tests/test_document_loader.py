import tempfile
import unittest
from pathlib import Path

import yaml

from rag.ingestion.document_loader import (
    DocumentLoadError,
    MAX_DOCUMENT_BYTES,
    REQUIRED_SECTIONS,
    load_document,
    load_knowledge_base,
    parse_front_matter,
)


class TestDocumentLoader(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.directory = (
            self.root / "runbooks" / "kubernetes"
        )

        self.directory.mkdir(parents=True)

        self.metadata = {
            "id": "RB-001",
            "title": "Test Runbook",
            "version": "1.0.0",
            "category": "kubernetes",
            "incident_type": "test_incident",
            "severity": "warning",
            "tags": ["kubernetes", "test"],
            "related_alerts": [
                "SREDeploymentUnavailable"
            ],
            "diagnostic_tools": ["list_pods"],
            "approval_required": True,
        }

        self.content = "# Test Runbook\n\n"

        for section in REQUIRED_SECTIONS:

            self.content += (
                f"## {section}\n\n"
                "Operational guidance.\n\n"
            )

    def write_document(
        self,
        name="test.md",
        metadata=None,
        content=None,
    ):

        if metadata is None:
            metadata = self.metadata

        if content is None:
            content = self.content

        path = self.directory / name

        text = (
            "---\n"
            + yaml.safe_dump(
                metadata,
                sort_keys=False,
            )
            + "---\n\n"
            + content
        )

        path.write_text(
            text,
            encoding="utf-8",
        )

        return path

    def test_valid_document(self):

        path = self.write_document()

        document = load_document(
            path,
            self.root,
        )

        self.assertEqual(
            document.metadata.id,
            "RB-001",
        )

        self.assertEqual(
            len(document.content_hash),
            64,
        )

        self.assertEqual(
            document.source,
            "runbooks/kubernetes/test.md",
        )

    def test_missing_front_matter(self):

        with self.assertRaises(DocumentLoadError):

            parse_front_matter("# Invalid document")

    def test_unclosed_front_matter(self):

        with self.assertRaises(DocumentLoadError):

            parse_front_matter(
                "---\nid: RB-001\n"
            )

    def test_duplicate_yaml_keys(self):

        with self.assertRaises(DocumentLoadError):

            parse_front_matter(
                "---\n"
                "id: RB-001\n"
                "id: RB-002\n"
                "---\n"
                "# Test"
            )

    def test_yaml_alias_rejected(self):

        with self.assertRaises(DocumentLoadError):

            parse_front_matter(
                "---\n"
                "tags: &tags [test]\n"
                "other: *tags\n"
                "---\n"
                "# Test"
            )

    def test_unsafe_yaml_rejected(self):

        with self.assertRaises(DocumentLoadError):

            parse_front_matter(
                "---\n"
                "value: !!python/object:example.Test {}\n"
                "---\n"
                "# Test"
            )

    def test_missing_metadata_field(self):

        metadata = self.metadata.copy()
        del metadata["version"]

        path = self.write_document(
            metadata=metadata
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_unknown_metadata_field(self):

        metadata = self.metadata.copy()
        metadata["unknown_field"] = "invalid"

        path = self.write_document(
            metadata=metadata
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_invalid_runbook_id(self):

        metadata = self.metadata.copy()
        metadata["id"] = "INVALID"

        path = self.write_document(
            metadata=metadata
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_invalid_severity(self):

        metadata = self.metadata.copy()
        metadata["severity"] = "invalid"

        path = self.write_document(
            metadata=metadata
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_approval_cannot_be_disabled(self):

        metadata = self.metadata.copy()
        metadata["approval_required"] = False

        path = self.write_document(
            metadata=metadata
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_duplicate_metadata_values(self):

        metadata = self.metadata.copy()
        metadata["tags"] = ["test", "test"]

        path = self.write_document(
            metadata=metadata
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_missing_required_section(self):

        content = self.content.replace(
            "## Safety Constraints",
            "## Other Section",
        )

        path = self.write_document(
            content=content
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_duplicate_section(self):

        path = self.write_document(
            content=(
                self.content
                + "\n## Overview\nDuplicate."
            )
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_category_directory_mismatch(self):

        metadata = self.metadata.copy()
        metadata["category"] = "policy"

        path = self.write_document(
            metadata=metadata
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_document_size_limit(self):

        path = self.directory / "large.md"

        path.write_bytes(
            b"x" * (MAX_DOCUMENT_BYTES + 1)
        )

        with self.assertRaises(DocumentLoadError):

            load_document(path, self.root)

    def test_duplicate_runbook_ids(self):

        self.write_document("first.md")
        self.write_document("second.md")

        with self.assertRaises(DocumentLoadError):

            load_knowledge_base(self.root)

    def test_empty_knowledge_base(self):

        with self.assertRaises(DocumentLoadError):

            load_knowledge_base(self.root)

    def test_readme_is_excluded(self):

        self.write_document()

        (self.root / "README.md").write_text(
            "# Documentation",
            encoding="utf-8",
        )

        documents = load_knowledge_base(
            self.root
        )

        self.assertEqual(len(documents), 1)

    def test_deterministic_document_order(self):

        metadata = self.metadata.copy()
        metadata["id"] = "RB-002"

        self.write_document(
            "a.md",
            metadata=metadata,
        )

        self.write_document("z.md")

        documents = load_knowledge_base(
            self.root
        )

        self.assertEqual(
            [
                doc.metadata.id
                for doc in documents
            ],
            ["RB-001", "RB-002"],
        )

    def test_hash_changes_with_content(self):

        path = self.write_document()

        first = load_document(
            path,
            self.root,
        )

        self.write_document(
            content=self.content + "\nNew guidance."
        )

        second = load_document(
            path,
            self.root,
        )

        self.assertNotEqual(
            first.content_hash,
            second.content_hash,
        )

    def test_hash_is_deterministic(self):

        path = self.write_document()

        first = load_document(path, self.root)
        second = load_document(path, self.root)

        self.assertEqual(
            first.content_hash,
            second.content_hash,
        )

    def test_document_outside_root_rejected(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "outside.md"

            path.write_text(
                self.content,
                encoding="utf-8",
            )

            with self.assertRaises(DocumentLoadError):

                load_document(path, self.root)


if __name__ == "__main__":
    unittest.main()
