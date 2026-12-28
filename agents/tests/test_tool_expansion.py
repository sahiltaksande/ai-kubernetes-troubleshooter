import unittest

from agents.mcp_client import ALLOWED_TOOLS

from agents.tool_selector import select_tools

from agents.tool_expansion import (
    detect_container_profiles,
    expand_from_response,
    expand_to_full,
)


class TestToolExpansion(unittest.TestCase):

    def setUp(self):

        self.selection = select_tools(
            "Investigate ImagePullBackOff.",
            ALLOWED_TOOLS,
        )

    def response(self, reason):

        return {
            "success": True,
            "data": [
                {
                    "name": "application-pod",
                    "containers": [
                        {"reason": reason}
                    ],
                }
            ],
        }

    def expand(self, response, tool="list_pods"):

        return expand_from_response(
            self.selection,
            ALLOWED_TOOLS,
            tool,
            response,
        )

    def test_matching_profile_retained(self):

        result = self.expand(
            self.response("ImagePullBackOff")
        )

        self.assertEqual(
            result,
            self.selection,
        )

    def test_unexpected_memory_failure(self):

        result = self.expand(
            self.response("OOMKilled")
        )

        self.assertEqual(result.profile, "full")

        self.assertEqual(
            set(result.selected_tools),
            ALLOWED_TOOLS,
        )

    def test_unexpected_crashloop(self):

        result = self.expand(
            self.response("CrashLoopBackOff")
        )

        self.assertEqual(result.profile, "full")

    def test_multiple_symptoms(self):

        response = self.response(
            "ImagePullBackOff"
        )

        response["data"].append({
            "containers": [
                {"reason": "OOMKilled"}
            ]
        })

        result = self.expand(response)

        self.assertEqual(result.profile, "full")

    def test_running_container_no_expansion(self):

        result = self.expand(
            self.response("Running")
        )

        self.assertEqual(
            result,
            self.selection,
        )

    def test_failed_tool_expands(self):

        result = self.expand({
            "success": False,
            "data": None,
        })

        self.assertEqual(result.profile, "full")

        self.assertEqual(
            result.reason,
            "diagnostic_tool_failure",
        )

    def test_expansion_preserves_existing_tools(self):

        result = self.expand(
            self.response("OOMKilled")
        )

        self.assertTrue(
            set(self.selection.selected_tools)
            .issubset(result.selected_tools)
        )

    def test_unauthorized_tools_never_added(self):

        result = expand_to_full(
            self.selection,
            ALLOWED_TOOLS | {"delete_namespace"},
            reason="test_expansion",
        )

        self.assertNotIn(
            "delete_namespace",
            result.selected_tools,
        )

    def test_full_profile_remains_full(self):

        full = select_tools(
            "Unknown incident.",
            ALLOWED_TOOLS,
        )

        result = expand_from_response(
            full,
            ALLOWED_TOOLS,
            "list_pods",
            self.response("OOMKilled"),
        )

        self.assertEqual(result, full)

    def test_full_expansion_idempotent(self):

        full = expand_to_full(
            self.selection,
            ALLOWED_TOOLS,
            reason="test_expansion",
        )

        result = expand_to_full(
            full,
            ALLOWED_TOOLS,
            reason="another_expansion",
        )

        self.assertEqual(result, full)

    def test_pod_details_supported(self):

        response = {
            "success": True,
            "data": {
                "containers": [
                    {"reason": "OOMKilled"}
                ]
            },
        }

        result = self.expand(
            response,
            tool="get_pod_details",
        )

        self.assertEqual(result.profile, "full")

    def test_historical_termination_ignored(self):

        response = {
            "success": True,
            "data": [{
                "containers": [{
                    "reason": "Running",
                    "last_termination": {
                        "reason": "OOMKilled"
                    },
                }]
            }],
        }

        self.assertEqual(
            self.expand(response),
            self.selection,
        )

    def test_log_message_not_classified(self):

        response = {
            "success": True,
            "data": [{
                "containers": [{
                    "reason": "Running",
                    "message": "OOMKilled",
                }]
            }],
        }

        self.assertEqual(
            self.expand(response),
            self.selection,
        )

    def test_unrelated_tool_not_classified(self):

        result = self.expand(
            self.response("OOMKilled"),
            tool="list_deployments",
        )

        self.assertEqual(
            result,
            self.selection,
        )

    def test_invalid_data_ignored(self):

        for value in (
            None,
            123,
            "OOMKilled",
            [None, 123],
            {"containers": "invalid"},
        ):

            with self.subTest(value=value):

                self.assertEqual(
                    detect_container_profiles(value),
                    frozenset(),
                )

    def test_invalid_reason_ignored(self):

        result = detect_container_profiles({
            "containers": [
                {"reason": ["OOMKilled"]},
                {"reason": None},
                {},
            ]
        })

        self.assertEqual(result, frozenset())

    def test_unselected_tool_rejected(self):

        with self.assertRaises(ValueError):

            self.expand(
                self.response("OOMKilled"),
                tool="get_pod_memory_usage",
            )

    def test_missing_previous_tool_rejected(self):

        with self.assertRaises(ValueError):

            expand_to_full(
                self.selection,
                {"list_pods"},
                reason="test_expansion",
            )

    def test_invalid_response_rejected(self):

        with self.assertRaises(TypeError):

            self.expand(None)

    def test_original_selection_unchanged(self):

        original = self.selection.to_dict()

        self.expand(
            self.response("OOMKilled")
        )

        self.assertEqual(
            self.selection.to_dict(),
            original,
        )


if __name__ == "__main__":

    unittest.main()
