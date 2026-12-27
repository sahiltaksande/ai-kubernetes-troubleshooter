import ast
import unittest

from datetime import datetime, timezone
from pathlib import Path

from kubernetes import client
from security.redaction import redact_text


# Load the diagnostic helper without starting the MCP
# server or initializing Kubernetes authentication.
source_path = Path(__file__).with_name("server.py")
tree = ast.parse(source_path.read_text(encoding="utf-8"))

helper = next(
    node for node in tree.body
    if isinstance(node, ast.FunctionDef)
    and node.name == "get_container_status"
)

namespace = {"redact_text": redact_text}

exec(
    compile(
        ast.Module(body=[helper], type_ignores=[]),
        str(source_path),
        "exec"
    ),
    namespace
)

get_container_status = namespace["get_container_status"]


class TestContainerDiagnostics(unittest.TestCase):

    def make_status(self, **kwargs):
        defaults = {
            "name": "application",
            "image": "python:3.12-slim",
            "image_id": "test-image",
            "ready": False,
            "restart_count": 0
        }

        defaults.update(kwargs)

        return client.V1ContainerStatus(**defaults)

    def test_healthy_running_container(self):
        status = self.make_status(
            ready=True,
            state=client.V1ContainerState(
                running=client.V1ContainerStateRunning()
            )
        )

        result = get_container_status(status)

        self.assertEqual(result["reason"], "Running")
        self.assertTrue(result["ready"])
        self.assertEqual(result["restart_count"], 0)
        self.assertIsNone(result["exit_code"])
        self.assertIsNone(result["last_termination"])

    def test_crashloop_with_previous_oomkill(self):
        status = self.make_status(
            restart_count=3,
            state=client.V1ContainerState(
                waiting=client.V1ContainerStateWaiting(
                    reason="CrashLoopBackOff"
                )
            ),
            last_state=client.V1ContainerState(
                terminated=client.V1ContainerStateTerminated(
                    reason="OOMKilled",
                    exit_code=137
                )
            )
        )

        result = get_container_status(status)

        self.assertEqual(
            result["reason"], "CrashLoopBackOff"
        )
        self.assertEqual(result["restart_count"], 3)
        self.assertEqual(
            result["last_termination"]["reason"],
            "OOMKilled"
        )
        self.assertEqual(
            result["last_termination"]["exit_code"],
            137
        )

    def test_current_terminated_container(self):
        status = self.make_status(
            state=client.V1ContainerState(
                terminated=client.V1ContainerStateTerminated(
                    reason="OOMKilled",
                    exit_code=137
                )
            )
        )

        result = get_container_status(status)

        self.assertEqual(result["reason"], "OOMKilled")
        self.assertEqual(result["exit_code"], 137)

    def test_running_after_previous_oomkill(self):
        status = self.make_status(
            ready=True,
            restart_count=1,
            state=client.V1ContainerState(
                running=client.V1ContainerStateRunning()
            ),
            last_state=client.V1ContainerState(
                terminated=client.V1ContainerStateTerminated(
                    reason="OOMKilled",
                    exit_code=137
                )
            )
        )

        result = get_container_status(status)

        self.assertTrue(result["ready"])
        self.assertEqual(result["reason"], "Running")
        self.assertIsNone(result["exit_code"])
        self.assertEqual(
            result["last_termination"]["reason"],
            "OOMKilled"
        )

    def test_missing_container_state(self):
        status = self.make_status(
            state=None,
            last_state=None
        )

        result = get_container_status(status)

        self.assertEqual(result["reason"], "Unknown")
        self.assertIsNone(result["exit_code"])
        self.assertIsNone(result["last_termination"])

    def test_termination_timestamps(self):
        started = datetime(
            2026, 12, 27, 10, 0, tzinfo=timezone.utc
        )

        finished = datetime(
            2026, 12, 27, 10, 1, tzinfo=timezone.utc
        )

        status = self.make_status(
            last_state=client.V1ContainerState(
                terminated=client.V1ContainerStateTerminated(
                    reason="OOMKilled",
                    exit_code=137,
                    started_at=started,
                    finished_at=finished
                )
            )
        )

        result = get_container_status(status)

        self.assertEqual(
            result["last_termination"]["started_at"],
            started.isoformat()
        )

        self.assertEqual(
            result["last_termination"]["finished_at"],
            finished.isoformat()
        )

    def test_previous_termination_message_redaction(self):
        secret = "AKIAIOSFODNN7EXAMPLE"

        status = self.make_status(
            last_state=client.V1ContainerState(
                terminated=client.V1ContainerStateTerminated(
                    reason="Error",
                    exit_code=1,
                    message=f"AWS credential: {secret}"
                )
            )
        )

        result = get_container_status(status)

        self.assertNotIn(
            secret,
            result["last_termination"]["message"]
        )

    def test_successfully_completed_container(self):
        status = self.make_status(
            state=client.V1ContainerState(
                terminated=client.V1ContainerStateTerminated(
                    reason="Completed",
                    exit_code=0
                )
            )
        )

        result = get_container_status(status)

        self.assertEqual(result["reason"], "Completed")
        self.assertEqual(result["exit_code"], 0)
        self.assertIsNone(result["last_termination"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
