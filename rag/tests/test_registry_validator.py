import tempfile
import unittest
from pathlib import Path

import yaml

from rag.ingestion.document_loader import (
    load_knowledge_base,
)

from rag.ingestion.registry_validator import (
    RegistryValidationError,
    load_custom_alert_names,
    validate_document_references,
    validate_knowledge_base_registries,
)

from rag.schemas import (
    RunbookDocument,
    RunbookMetadata,
)


class TestRegistryValidator(unittest.TestCase):

    def setUp(self):

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        self.rules_path = (
            self.root / "prometheus-rules.yaml"
        )

        self.allowed_tools = frozenset({
            "list_pods",
            "get_pod_details",
        })

        self.allowed_alerts = frozenset({
            "SREDeploymentUnavailable",
            "CPUThrottlingHigh",
        })

        self.metadata = {
            "id": "RB-001",
            "title": "Test Runbook",
            "version": "1.0.0",
            "category": "kubernetes",
            "incident_type": "test_incident",
            "severity": "warning",
            "tags": ["test"],
            "related_alerts": [
                "SREDeploymentUnavailable"
            ],
            "diagnostic_tools": ["list_pods"],
            "approval_required": True,
        }

    def make_document(self, **updates):

        metadata = {
            **self.metadata,
            **updates,
        }

        return RunbookDocument(
            metadata=RunbookMetadata.model_validate(
                metadata
            ),
            source="runbooks/kubernetes/test.md",
            content="Test operational guidance.",
            content_hash="a" * 64,
        )

    def validate(self, documents):

        validate_document_references(
            documents,
            allowed_tools=self.allowed_tools,
            allowed_alerts=self.allowed_alerts,
        )

    def write_rules(self, rules):

        manifest = {
            "apiVersion": "monitoring.coreos.com/v1",
            "kind": "PrometheusRule",
            "spec": {
                "groups": [
                    {
                        "name": "test.rules",
                        "rules": rules,
                    }
                ]
            },
        }

        self.rules_path.write_text(
            yaml.safe_dump(manifest),
            encoding="utf-8",
        )

    def test_valid_references(self):

        self.validate([
            self.make_document()
        ])

    def test_unknown_tool_rejected(self):

        document = self.make_document(
            diagnostic_tools=["delete_pod"]
        )

        with self.assertRaisesRegex(
            RegistryValidationError,
            "delete_pod",
        ):

            self.validate([document])

    def test_unknown_alert_rejected(self):

        document = self.make_document(
            related_alerts=["NonexistentAlert"]
        )

        with self.assertRaisesRegex(
            RegistryValidationError,
            "NonexistentAlert",
        ):

            self.validate([document])

    def test_multiple_errors_reported(self):

        document = self.make_document(
            diagnostic_tools=["delete_pod"],
            related_alerts=["NonexistentAlert"],
        )

        with self.assertRaises(
            RegistryValidationError
        ) as context:

            self.validate([document])

        message = str(context.exception)

        self.assertIn("delete_pod", message)
        self.assertIn("NonexistentAlert", message)

    def test_approved_external_alert(self):

        document = self.make_document(
            related_alerts=["CPUThrottlingHigh"]
        )

        self.validate([document])

    def test_empty_alert_list_allowed(self):

        document = self.make_document(
            related_alerts=[]
        )

        self.validate([document])

    def test_load_custom_alert_names(self):

        self.write_rules([
            {
                "alert": "SREDeploymentUnavailable",
                "expr": "vector(1)",
            },
            {
                "alert": "SREPodCrashLoopBackOff",
                "expr": "vector(1)",
            },
        ])

        names = load_custom_alert_names(
            self.rules_path
        )

        self.assertEqual(
            names,
            frozenset({
                "SREDeploymentUnavailable",
                "SREPodCrashLoopBackOff",
            }),
        )

    def test_recording_rules_are_ignored(self):

        self.write_rules([
            {
                "record": "test:metric",
                "expr": "vector(1)",
            },
            {
                "alert": "TestAlert",
                "expr": "vector(1)",
            },
        ])

        names = load_custom_alert_names(
            self.rules_path
        )

        self.assertEqual(
            names,
            frozenset({"TestAlert"}),
        )

    def test_missing_rules_file(self):

        with self.assertRaises(
            RegistryValidationError
        ):

            load_custom_alert_names(
                self.rules_path
            )

    def test_invalid_alert_name(self):

        self.write_rules([
            {
                "alert": "",
                "expr": "vector(1)",
            }
        ])

        with self.assertRaises(
            RegistryValidationError
        ):

            load_custom_alert_names(
                self.rules_path
            )

    def test_empty_alert_registry(self):

        self.write_rules([])

        with self.assertRaises(
            RegistryValidationError
        ):

            load_custom_alert_names(
                self.rules_path
            )

    def test_empty_document_collection(self):

        with self.assertRaises(
            RegistryValidationError
        ):

            validate_knowledge_base_registries([])

    def test_actual_knowledge_base(self):

        documents = load_knowledge_base()

        result = (
            validate_knowledge_base_registries(
                documents
            )
        )

        self.assertEqual(
            result["status"],
            "passed",
        )

        self.assertEqual(
            result["validated_documents"],
            len(documents),
        )


if __name__ == "__main__":
    unittest.main()
