import unittest

from copy import deepcopy

from agents.evidence_optimizer import (
    compress_container,
    compress_diagnostic_data,
    project_tool_response,
    serialized_size,
)


def make_container():

    return {
        "name": "application",
        "ready": True,
        "restart_count": 3,
        "reason": "Running",
        "message": None,
        "exit_code": None,
        "last_termination": None,
    }


def make_pod():

    return {
        "name": "application-pod",
        "namespace": "devsecops",
        "phase": "Running",
        "node": "kind-worker",
        "containers": [make_container()],
    }


def make_response():

    return {
        "tool": "list_pods",
        "success": True,
        "data": [
            make_pod()
            for _ in range(10)
        ],
        "error": None,
        "latency_ms": 1.5,
        "evidence_id": "E1",
    }


class TestContainerEvidenceCompression(
    unittest.TestCase
):

    def test_optional_nulls_removed(self):

        container = make_container()

        self.assertEqual(
            compress_container(container),
            3,
        )

        self.assertNotIn("message", container)
        self.assertNotIn("exit_code", container)
        self.assertNotIn("last_termination", container)

    def test_readiness_preserved(self):

        container = make_container()
        container["ready"] = False

        compress_container(container)

        self.assertIs(container["ready"], False)

    def test_restart_count_preserved(self):

        container = make_container()

        compress_container(container)

        self.assertEqual(
            container["restart_count"],
            3,
        )

    def test_current_reason_preserved(self):

        container = make_container()
        container["reason"] = "CrashLoopBackOff"

        compress_container(container)

        self.assertEqual(
            container["reason"],
            "CrashLoopBackOff",
        )

    def test_error_message_preserved(self):

        container = make_container()
        container["message"] = "Missing configuration"

        compress_container(container)

        self.assertEqual(
            container["message"],
            "Missing configuration",
        )

    def test_zero_exit_code_preserved(self):

        container = make_container()
        container["exit_code"] = 0

        compress_container(container)

        self.assertEqual(container["exit_code"], 0)

    def test_nonzero_exit_code_preserved(self):

        container = make_container()
        container["exit_code"] = 137

        compress_container(container)

        self.assertEqual(container["exit_code"], 137)

    def test_historical_termination_preserved(self):

        container = make_container()

        container["last_termination"] = {
            "reason": "OOMKilled",
            "exit_code": 137,
            "message": None,
            "started_at": "2026-12-28T09:00:00Z",
            "finished_at": "2026-12-28T09:01:00Z",
        }

        compress_container(container)

        termination = container["last_termination"]

        self.assertEqual(
            termination["reason"],
            "OOMKilled",
        )

        self.assertEqual(
            termination["exit_code"],
            137,
        )

        self.assertNotIn("message", termination)

        self.assertEqual(
            termination["started_at"],
            "2026-12-28T09:00:00Z",
        )

        self.assertEqual(
            termination["finished_at"],
            "2026-12-28T09:01:00Z",
        )

    def test_unknown_null_field_preserved(self):

        container = make_container()
        container["future_field"] = None

        compress_container(container)

        self.assertIn("future_field", container)

    def test_incomplete_schema_preserved(self):

        container = {
            "name": "application",
            "message": None,
        }

        original = deepcopy(container)

        self.assertEqual(
            compress_container(container),
            0,
        )

        self.assertEqual(container, original)

    def test_invalid_container_ignored(self):

        self.assertEqual(
            compress_container(None),
            0,
        )

    def test_unrelated_tool_unchanged(self):

        data = [make_pod()]
        original = deepcopy(data)

        self.assertEqual(
            compress_diagnostic_data(
                "get_pod_logs",
                data,
            ),
            0,
        )

        self.assertEqual(data, original)

    def test_pod_details_supported(self):

        data = make_pod()

        data["resources"] = [{
            "limits": {"memory": "64Mi"}
        }]

        original_resources = deepcopy(
            data["resources"]
        )

        self.assertEqual(
            compress_diagnostic_data(
                "get_pod_details",
                data,
            ),
            3,
        )

        self.assertEqual(
            data["resources"],
            original_resources,
        )

    def test_multiple_containers_preserved(self):

        pod = make_pod()

        pod["containers"].append(make_container())

        compress_diagnostic_data(
            "list_pods",
            [pod],
        )

        self.assertEqual(
            len(pod["containers"]),
            2,
        )

    def test_projection_description_present(self):

        projected = project_tool_response(
            "list_pods",
            make_response(),
        )

        self.assertIn(
            "evidence_projection",
            projected,
        )

    def test_all_pods_preserved(self):

        projected = project_tool_response(
            "list_pods",
            make_response(),
        )

        self.assertEqual(
            len(projected["data"]),
            10,
        )

    def test_original_response_unchanged(self):

        response = make_response()
        original = deepcopy(response)

        project_tool_response(
            "list_pods",
            response,
        )

        self.assertEqual(response, original)

    def test_evidence_id_preserved(self):

        projected = project_tool_response(
            "list_pods",
            make_response(),
        )

        self.assertEqual(
            projected["evidence_id"],
            "E1",
        )

    def test_small_response_falls_back(self):

        response = make_response()
        response["data"] = [make_pod()]

        projected = project_tool_response(
            "list_pods",
            response,
        )

        self.assertNotIn(
            "evidence_projection",
            projected,
        )

        self.assertEqual(
            projected["data"],
            response["data"],
        )

    def test_compression_reduces_payload(self):

        response = make_response()

        metadata_only = deepcopy(response)

        for field in (
            "tool",
            "error",
            "latency_ms",
        ):

            metadata_only.pop(field)

        projected = project_tool_response(
            "list_pods",
            response,
        )

        self.assertLess(
            serialized_size(projected),
            serialized_size(metadata_only),
        )

    def test_failed_response_preserved(self):

        response = make_response()
        response["success"] = False

        self.assertEqual(
            project_tool_response(
                "list_pods",
                response,
            ),
            response,
        )

    def test_existing_projection_metadata_preserved(self):

        response = make_response()

        response["evidence_projection"] = {
            "custom": True
        }

        projected = project_tool_response(
            "list_pods",
            response,
        )

        self.assertEqual(
            projected["evidence_projection"],
            {"custom": True},
        )

        self.assertEqual(
            projected["data"],
            response["data"],
        )


if __name__ == "__main__":

    unittest.main()
