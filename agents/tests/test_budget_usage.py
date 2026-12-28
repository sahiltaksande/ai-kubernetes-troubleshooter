import unittest

from agents.budget import (
    InvestigationBudget,
    BudgetExceeded,
)

from agents.configuration.agent_settings import (
    AgentSettings,
)


class TestBudgetUsage(unittest.TestCase):

    def setUp(self):

        self.budget = InvestigationBudget(
            limits=AgentSettings(
                max_llm_requests=5,
                max_tool_calls=5,
                max_total_tokens=10000,
                max_duration_seconds=60,
            )
        )

    def test_initial_usage_complete(self):

        self.assertTrue(self.budget.usage_complete)

        self.assertEqual(
            self.budget.unknown_usage_requests,
            0,
        )

    def test_reservation_creates_unknown_usage(self):

        self.budget.reserve_llm_request(1000)

        self.assertFalse(self.budget.usage_complete)

        self.assertEqual(
            self.budget.unknown_usage_requests,
            1,
        )

    def test_complete_usage(self):

        self.budget.reserve_llm_request(1000)

        self.budget.record_usage(
            input_tokens=500,
            output_tokens=100,
            thinking_tokens=50,
            total_tokens=650,
        )

        self.assertTrue(self.budget.usage_complete)

        self.assertEqual(
            self.budget.complete_usage_requests,
            1,
        )

        self.assertEqual(
            self.budget.usage_recorded_requests,
            1,
        )

    def test_usage_without_reservation(self):

        with self.assertRaises(ValueError):

            self.budget.record_usage(500, 100, 600)

        self.assertEqual(self.budget.total_tokens, 0)

    def test_duplicate_usage_recording(self):

        self.budget.reserve_llm_request(1000)

        self.budget.record_usage(500, 100, 600)

        with self.assertRaises(ValueError):

            self.budget.record_usage(500, 100, 600)

        self.assertEqual(self.budget.total_tokens, 600)

    def test_incomplete_metadata(self):

        self.budget.reserve_llm_request(1000)

        self.budget.record_usage(
            500,
            100,
            600,
            usage_complete=False,
        )

        self.assertFalse(self.budget.usage_complete)

        self.assertEqual(
            self.budget.complete_usage_requests,
            0,
        )

        self.assertEqual(
            self.budget.usage_recorded_requests,
            1,
        )

    def test_unreconciled_token_usage(self):

        self.budget.reserve_llm_request(1000)

        self.budget.record_usage(
            500,
            100,
            700,
        )

        self.assertFalse(self.budget.usage_complete)

        self.assertEqual(
            self.budget.total_tokens,
            700,
        )

    def test_missing_provider_response(self):

        self.budget.reserve_llm_request(1000)

        self.assertEqual(
            self.budget.usage_recorded_requests,
            0,
        )

        self.assertEqual(
            self.budget.unknown_usage_requests,
            1,
        )

    def test_multiple_complete_requests(self):

        for _ in range(3):

            self.budget.reserve_llm_request(1000)

            self.budget.record_usage(
                500,
                100,
                600,
            )

        self.assertTrue(self.budget.usage_complete)

        self.assertEqual(self.budget.total_tokens, 1800)

        self.assertEqual(
            self.budget.complete_usage_requests,
            3,
        )

    def test_mixed_usage_completeness(self):

        self.budget.reserve_llm_request(1000)

        self.budget.record_usage(500, 100, 600)

        self.budget.reserve_llm_request(1000)

        self.budget.record_usage(
            500,
            100,
            600,
            usage_complete=False,
        )

        self.budget.reserve_llm_request(1000)

        self.assertEqual(self.budget.llm_requests, 3)

        self.assertEqual(
            self.budget.usage_recorded_requests,
            2,
        )

        self.assertEqual(
            self.budget.complete_usage_requests,
            1,
        )

        self.assertEqual(
            self.budget.unknown_usage_requests,
            2,
        )

        self.assertFalse(self.budget.usage_complete)

    def test_actual_overrun_preserves_usage(self):

        self.budget.reserve_llm_request(9000)

        with self.assertRaises(BudgetExceeded):

            self.budget.record_usage(
                input_tokens=9500,
                output_tokens=1000,
                total_tokens=10500,
            )

        self.assertEqual(
            self.budget.total_tokens,
            10500,
        )

        self.assertEqual(
            self.budget.complete_usage_requests,
            1,
        )

        self.assertTrue(self.budget.usage_complete)

    def test_invalid_usage_types(self):

        self.budget.reserve_llm_request(1000)

        for value in (
            True,
            100.5,
            "100",
            None,
            -1,
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    self.budget.record_usage(
                        value,
                        100,
                        600,
                    )

        self.assertEqual(self.budget.total_tokens, 0)

        self.assertEqual(
            self.budget.usage_recorded_requests,
            0,
        )

    def test_invalid_completeness_flag(self):

        self.budget.reserve_llm_request(1000)

        with self.assertRaises(ValueError):

            self.budget.record_usage(
                500,
                100,
                600,
                usage_complete=1,
            )

        self.assertEqual(self.budget.total_tokens, 0)

    def test_invalid_reservation_estimates(self):

        for value in (
            True,
            100.5,
            "100",
            None,
            0,
            -1,
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    self.budget.reserve_llm_request(value)

        self.assertEqual(self.budget.llm_requests, 0)

    def test_summary_usage_fields(self):

        self.budget.reserve_llm_request(1000)

        self.budget.record_usage(500, 100, 600)

        self.budget.reserve_llm_request(1000)

        summary = self.budget.summary()

        self.assertEqual(
            summary["usage_recorded_requests"],
            1,
        )

        self.assertEqual(
            summary["complete_usage_requests"],
            1,
        )

        self.assertEqual(
            summary["unknown_usage_requests"],
            1,
        )

        self.assertFalse(summary["usage_complete"])

    def test_rejected_reservation_not_counted(self):

        with self.assertRaises(BudgetExceeded):

            self.budget.reserve_llm_request(10001)

        self.assertEqual(self.budget.llm_requests, 0)

        self.assertEqual(
            self.budget.unknown_usage_requests,
            0,
        )

        self.assertTrue(self.budget.usage_complete)


if __name__ == "__main__":

    unittest.main()
