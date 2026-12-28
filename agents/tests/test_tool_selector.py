import unittest

from agents.mcp_client import ALLOWED_TOOLS

from agents.tool_selector import (
    CORE_TOOLS,
    PROFILE_TOOLS,
    select_tools,
)


class TestToolSelector(unittest.TestCase):

    def select(self, incident, **kwargs):

        return select_tools(
            incident,
            ALLOWED_TOOLS,
            **kwargs,
        )

    def test_memory_profile(self):

        result = self.select(
            "Investigate OOMKilled container."
        )

        self.assertEqual(result.profile, "memory")

        self.assertIn(
            "get_pod_memory_usage",
            result.selected_tools,
        )

    def test_crashloop_profile(self):

        result = self.select(
            "Investigate CrashLoopBackOff."
        )

        self.assertEqual(result.profile, "crashloop")

        self.assertIn(
            "get_pod_logs",
            result.selected_tools,
        )

    def test_image_pull_profile(self):

        result = self.select(
            "Pod is in ImagePullBackOff."
        )

        self.assertEqual(result.profile, "image_pull")

        self.assertNotIn(
            "get_container_cpu_throttling",
            result.selected_tools,
        )

    def test_cpu_profile(self):

        result = self.select(
            "Investigate CPU throttling."
        )

        self.assertEqual(result.profile, "cpu")

        self.assertIn(
            "get_container_cpu_throttling",
            result.selected_tools,
        )

    def test_scheduling_profile(self):

        result = self.select(
            "Pod is unschedulable."
        )

        self.assertEqual(result.profile, "scheduling")

    def test_insufficient_cpu_is_scheduling(self):

        result = self.select(
            "Pod has insufficient CPU for scheduling."
        )

        self.assertEqual(result.profile, "scheduling")

    def test_readiness_profile(self):

        result = self.select(
            "Readiness probe is failing."
        )

        self.assertEqual(result.profile, "readiness")

    def test_unknown_incident_fallback(self):

        result = self.select(
            "Something is wrong with the application."
        )

        self.assertEqual(result.profile, "full")

        self.assertEqual(
            result.reason,
            "unknown_incident",
        )

    def test_ambiguous_incident_fallback(self):

        result = self.select(
            "OOMKilled and CPU throttling detected."
        )

        self.assertEqual(result.profile, "full")

        self.assertEqual(
            result.reason,
            "ambiguous_incident",
        )

    def test_recovery_fallback(self):

        result = self.select(
            "Verify recovery after OOMKilled."
        )

        self.assertEqual(result.profile, "full")

    def test_health_check_fallback(self):

        result = self.select(
            "Perform a cluster health check."
        )

        self.assertEqual(result.profile, "full")

    def test_disabled_selection(self):

        result = self.select(
            "Investigate OOMKilled.",
            enabled=False,
        )

        self.assertEqual(result.profile, "full")

        self.assertEqual(
            result.reason,
            "selection_disabled",
        )

    def test_core_tools_preserved(self):

        for incident in (
            "OOMKilled",
            "CrashLoopBackOff",
            "ImagePullBackOff",
            "CPU throttling",
            "Unschedulable",
            "Readiness probe",
        ):

            with self.subTest(incident=incident):

                result = self.select(incident)

                self.assertTrue(
                    CORE_TOOLS.issubset(
                        result.selected_tools
                    )
                )

    def test_all_profiles_authorized(self):

        for profile in PROFILE_TOOLS.values():

            self.assertTrue(
                profile.issubset(ALLOWED_TOOLS)
            )

        self.assertTrue(
            CORE_TOOLS.issubset(ALLOWED_TOOLS)
        )

    def test_unauthorized_tools_excluded(self):

        available = (
            ALLOWED_TOOLS
            | {"delete_namespace", "execute_shell"}
        )

        result = select_tools(
            "Unknown incident.",
            available,
        )

        self.assertEqual(
            set(result.selected_tools),
            ALLOWED_TOOLS,
        )

    def test_unavailable_tools_not_invented(self):

        result = select_tools(
            "OOMKilled",
            {"list_pods"},
        )

        self.assertEqual(
            result.selected_tools,
            ("list_pods",),
        )

        self.assertEqual(
            result.reason,
            "incomplete_tool_registry",
        )

    def test_empty_registry(self):

        result = select_tools(
            "OOMKilled",
            [],
        )

        self.assertEqual(result.selected_tools, ())

    def test_case_insensitive_matching(self):

        result = self.select(
            "INVESTIGATE IMAGEPULLBACKOFF"
        )

        self.assertEqual(result.profile, "image_pull")

    def test_deterministic_ordering(self):

        first = self.select("OOMKilled")

        second = select_tools(
            "OOMKilled",
            reversed(sorted(ALLOWED_TOOLS)),
        )

        self.assertEqual(first, second)

    def test_specialized_profile_reduces_tools(self):

        result = self.select("ImagePullBackOff")

        self.assertLess(
            result.selected_tool_count,
            result.available_tool_count,
        )

    def test_count_reconciliation(self):

        result = self.select("OOMKilled")

        self.assertEqual(
            result.selected_tool_count
            + result.excluded_tool_count,
            result.available_tool_count,
        )

    def test_serializable_metrics(self):

        result = self.select("OOMKilled")

        metrics = result.to_dict()

        self.assertEqual(
            metrics["selected_tool_count"],
            len(metrics["selected_tools"]),
        )

    def test_empty_incident_rejected(self):

        for value in ("", "  ", None, 123):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    self.select(value)

    def test_invalid_enabled_flag(self):

        with self.assertRaises(TypeError):

            self.select(
                "OOMKilled",
                enabled="false",
            )

    def test_invalid_registry_type(self):

        with self.assertRaises(TypeError):

            select_tools(
                "OOMKilled",
                "list_pods",
            )

    def test_no_incident_content_in_metrics(self):

        incident = (
            "OOMKilled unique-private-test-content"
        )

        result = self.select(incident)

        self.assertNotIn(
            incident,
            str(result.to_dict()),
        )


if __name__ == "__main__":

    unittest.main()
