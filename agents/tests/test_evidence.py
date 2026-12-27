import unittest

from agents.evidence import (
    EvidenceRegistry,
    EvidenceLimitExceeded
)


class TestEvidenceRegistry(unittest.TestCase):

    def setUp(self):

        self.registry = EvidenceRegistry()

        self.result = {
            "success": True,
            "data": [
                {
                    "name": "test-pod",
                    "phase": "Pending",
                    "reason": "ImagePullBackOff"
                }
            ],
            "latency_ms": 25.4
        }

    def add_evidence(self):

        return self.registry.add(
            tool="list_pods",
            arguments={},
            result=self.result
        )

    def test_register_evidence(self):

        evidence_id = self.add_evidence()

        self.assertEqual(evidence_id, "E1")

        record = self.registry.get("E1")

        self.assertEqual(record["tool"], "list_pods")
        self.assertEqual(record["data"], self.result["data"])
        self.assertIn("collected_at", record)

    def test_unique_evidence_ids(self):

        self.assertEqual(self.add_evidence(), "E1")
        self.assertEqual(self.add_evidence(), "E2")

    def test_failed_tool_rejected(self):

        with self.assertRaises(ValueError):

            self.registry.add(
                "list_pods",
                {},
                {"success": False}
            )

    def test_missing_data_rejected(self):

        with self.assertRaises(ValueError):

            self.registry.add(
                "list_pods",
                {},
                {"success": True}
            )

    def test_unknown_evidence_id(self):

        with self.assertRaises(KeyError):
            self.registry.get("E99")

    def test_evidence_size_limit(self):

        registry = EvidenceRegistry(
            max_total_bytes=10
        )

        with self.assertRaises(EvidenceLimitExceeded):

            registry.add(
                "list_pods",
                {},
                self.result
            )

        self.assertEqual(
            registry.summary()["evidence_count"],
            0
        )

    def test_original_data_is_protected(self):

        self.add_evidence()

        self.result["data"][0]["phase"] = "Running"

        record = self.registry.get("E1")

        self.assertEqual(
            record["data"][0]["phase"],
            "Pending"
        )

    def test_returned_data_is_protected(self):

        self.add_evidence()

        record = self.registry.get("E1")
        record["data"][0]["phase"] = "Running"

        self.assertEqual(
            self.registry.get("E1")["data"][0]["phase"],
            "Pending"
        )

    def test_summary(self):

        self.add_evidence()

        summary = self.registry.summary()

        self.assertEqual(summary["evidence_count"], 1)
        self.assertGreater(summary["total_bytes"], 0)

        self.assertEqual(
            summary["remaining_bytes"],
            summary["max_total_bytes"] - summary["total_bytes"]
        )


if __name__ == "__main__":
    unittest.main()
