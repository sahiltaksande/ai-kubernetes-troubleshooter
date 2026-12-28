import unittest

from agents.configuration.agent_settings import (
    AgentSettings,
)

from agents.dynamic_budget import (
    allocate_budget,
    expand_budget,
)


class TestDynamicBudget(unittest.TestCase):

    def setUp(self):

        self.limits = AgentSettings(
            max_llm_requests=8,
            max_tool_calls=12,
            max_total_tokens=20000,
            max_duration_seconds=180,
            dynamic_budget_enabled=True,
        )

    def allocate(self, incident):

        return allocate_budget(
            incident,
            self.limits,
        )

    def test_image_pull_simple(self):

        result = self.allocate("ImagePullBackOff")

        self.assertEqual(result.profile, "simple")
        self.assertEqual(result.max_llm_requests, 4)
        self.assertEqual(result.max_tool_calls, 5)
        self.assertEqual(result.max_total_tokens, 12000)

    def test_scheduling_simple(self):

        result = self.allocate("Unschedulable pod")

        self.assertEqual(result.profile, "simple")

    def test_memory_moderate(self):

        result = self.allocate("OOMKilled")

        self.assertEqual(result.profile, "moderate")
        self.assertEqual(result.max_llm_requests, 6)
        self.assertEqual(result.max_tool_calls, 8)
        self.assertEqual(result.max_total_tokens, 16000)

    def test_crashloop_moderate(self):

        result = self.allocate("CrashLoopBackOff")

        self.assertEqual(result.profile, "moderate")

    def test_cpu_moderate(self):

        result = self.allocate("CPU throttling")

        self.assertEqual(result.profile, "moderate")

    def test_readiness_moderate(self):

        result = self.allocate("Readiness probe failure")

        self.assertEqual(result.profile, "moderate")

    def test_unknown_full(self):

        result = self.allocate("Application problems")

        self.assertEqual(result.profile, "full")
        self.assertEqual(result.max_total_tokens, 20000)

    def test_health_full(self):

        result = self.allocate("Cluster health check")

        self.assertEqual(result.profile, "full")

    def test_recovery_full(self):

        result = self.allocate("Verify OOMKilled recovery")

        self.assertEqual(result.profile, "full")

    def test_ambiguous_full(self):

        result = self.allocate(
            "OOMKilled and CPU throttling"
        )

        self.assertEqual(result.profile, "full")

    def test_disabled_preserves_limits(self):

        limits = AgentSettings(
            dynamic_budget_enabled=False,
            max_llm_requests=7,
            max_tool_calls=10,
            max_total_tokens=18000,
        )

        result = allocate_budget(
            "ImagePullBackOff",
            limits,
        )

        self.assertEqual(result.profile, "full")
        self.assertEqual(result.max_llm_requests, 7)
        self.assertEqual(result.max_tool_calls, 10)
        self.assertEqual(result.max_total_tokens, 18000)

    def test_custom_limits_never_exceeded(self):

        limits = AgentSettings(
            dynamic_budget_enabled=True,
            max_llm_requests=2,
            max_tool_calls=3,
            max_total_tokens=5000,
        )

        result = allocate_budget(
            "OOMKilled",
            limits,
        )

        self.assertEqual(result.max_llm_requests, 2)
        self.assertEqual(result.max_tool_calls, 3)
        self.assertEqual(result.max_total_tokens, 5000)

    def test_expansion_to_global_limits(self):

        initial = self.allocate("ImagePullBackOff")

        expanded = expand_budget(
            initial,
            self.limits,
            reason="additional_evidence_required",
        )

        self.assertEqual(expanded.profile, "full")
        self.assertEqual(expanded.max_llm_requests, 8)
        self.assertEqual(expanded.max_tool_calls, 12)
        self.assertEqual(expanded.max_total_tokens, 20000)

    def test_expansion_preserves_initial_allocation(self):

        initial = self.allocate("ImagePullBackOff")

        original = initial.to_dict()

        expand_budget(
            initial,
            self.limits,
            reason="test",
        )

        self.assertEqual(initial.to_dict(), original)

    def test_expansion_idempotent(self):

        initial = self.allocate("Unknown incident")

        expanded = expand_budget(
            initial,
            self.limits,
            reason="test",
        )

        self.assertEqual(initial, expanded)

    def test_expansion_rejects_incompatible_limits(self):

        initial = self.allocate("ImagePullBackOff")

        smaller = AgentSettings(
            max_llm_requests=2,
            max_tool_calls=2,
            max_total_tokens=1000,
        )

        with self.assertRaises(ValueError):

            expand_budget(
                initial,
                smaller,
                reason="test",
            )

    def test_invalid_incident_rejected(self):

        for value in ("", " ", None, 123):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    self.allocate(value)

    def test_invalid_settings_rejected(self):

        with self.assertRaises(TypeError):

            allocate_budget("OOMKilled", None)

    def test_invalid_configuration_rejected(self):

        with self.assertRaises(TypeError):

            AgentSettings(
                dynamic_budget_enabled="true"
            )

    def test_metrics_serializable(self):

        result = self.allocate("OOMKilled")

        metrics = result.to_dict()

        self.assertEqual(metrics["profile"], "moderate")
        self.assertEqual(metrics["max_total_tokens"], 16000)


if __name__ == "__main__":

    unittest.main()
