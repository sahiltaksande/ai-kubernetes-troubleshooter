import json
import unittest

from copy import deepcopy

from agents.evidence_optimizer import (
    compact_json,
    project_tool_response,
    serialized_size,
)


class TestEvidenceOptimizer(unittest.TestCase):

    def setUp(self):

        self.result = {
            "tool": "get_pod_details",
            "success": True,
            "data": {
                "pod": "test-pod",
                "namespace": "devsecops",
                "restart_count": 3,
                "reason": "OOMKilled",
                "memory_limit": "64Mi",
            },
            "error": None,
            "latency_ms": 12.5,
            "evidence_id": "E1",
        }

    def project(self, result=None):

        return project_tool_response(
            "get_pod_details",
            self.result if result is None else result,
        )

    def test_redundant_tool_removed(self):

        self.assertNotIn("tool", self.project())

    def test_latency_removed(self):

        self.assertNotIn("latency_ms", self.project())

    def test_null_error_removed(self):

        self.assertNotIn("error", self.project())

    def test_success_preserved(self):

        self.assertIs(
            self.project()["success"],
            True,
        )

    def test_evidence_id_preserved(self):

        self.assertEqual(
            self.project()["evidence_id"],
            "E1",
        )

    def test_diagnostic_data_preserved(self):

        self.assertEqual(
            self.project()["data"],
            self.result["data"],
        )

    def test_original_response_unchanged(self):

        original = deepcopy(self.result)

        self.project()

        self.assertEqual(self.result, original)

    def test_nested_data_isolated(self):

        projected = self.project()

        projected["data"]["restart_count"] = 100

        self.assertEqual(
            self.result["data"]["restart_count"],
            3,
        )

    def test_failed_response_unchanged(self):

        result = {
            "success": False,
            "error": "Diagnostic tool failed.",
            "latency_ms": 5,
        }

        self.assertEqual(
            self.project(result),
            result,
        )

    def test_unregistered_response_unchanged(self):

        result = deepcopy(self.result)

        result.pop("evidence_id")

        self.assertEqual(
            self.project(result),
            result,
        )

    def test_missing_data_unchanged(self):

        result = deepcopy(self.result)

        result["data"] = None

        self.assertEqual(
            self.project(result),
            result,
        )

    def test_mismatched_tool_preserved(self):

        result = deepcopy(self.result)

        result["tool"] = "another_tool"

        self.assertEqual(
            self.project(result)["tool"],
            "another_tool",
        )

    def test_non_null_error_preserved(self):

        result = deepcopy(self.result)

        result["error"] = "Unexpected metadata"

        self.assertEqual(
            self.project(result)["error"],
            "Unexpected metadata",
        )

    def test_unknown_fields_preserved(self):

        result = deepcopy(self.result)

        result["additional_metadata"] = {
            "truncated": True
        }

        self.assertEqual(
            self.project(result)["additional_metadata"],
            result["additional_metadata"],
        )

    def test_projection_reduces_size(self):

        self.assertLess(
            serialized_size(self.project()),
            serialized_size(self.result),
        )

    def test_compact_json_preserves_values(self):

        compact = compact_json(self.result)

        self.assertEqual(
            json.loads(compact),
            self.result,
        )

    def test_compact_json_reduces_size(self):

        self.assertLess(
            len(compact_json(self.result).encode("utf-8")),
            serialized_size(self.result),
        )

    def test_unicode_preserved(self):

        value = {"message": "नमस्कार"}

        self.assertEqual(
            json.loads(compact_json(value)),
            value,
        )

    def test_invalid_tool_name(self):

        with self.assertRaises(ValueError):

            project_tool_response("", self.result)

    def test_invalid_response_type(self):

        with self.assertRaises(TypeError):

            project_tool_response(
                "get_pod_details",
                [],
            )


if __name__ == "__main__":

    unittest.main()
