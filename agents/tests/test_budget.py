import unittest

from agents.budget import (
    InvestigationBudget,
    BudgetExceeded
)

from agents.configuration.agent_settings import AgentSettings


class BudgetTests(unittest.TestCase):

    def setUp(self):

        self.budget = InvestigationBudget(
            limits=AgentSettings(
                max_llm_requests=2,
                max_tool_calls=3,
                max_total_tokens=1000,
                max_duration_seconds=60
            )
        )

    def test_initial_state(self):

        self.assertEqual(self.budget.llm_requests, 0)
        self.assertEqual(self.budget.tool_calls, 0)
        self.assertEqual(self.budget.total_tokens, 0)

    def test_llm_request_limit(self):

        self.budget.reserve_llm_request(100)
        self.budget.reserve_llm_request(100)

        with self.assertRaises(BudgetExceeded):
            self.budget.reserve_llm_request(100)

        self.assertEqual(self.budget.llm_requests, 2)

    def test_tool_call_limit(self):

        for _ in range(3):
            self.budget.reserve_tool_call()

        with self.assertRaises(BudgetExceeded):
            self.budget.reserve_tool_call()

        self.assertEqual(self.budget.tool_calls, 3)

    def test_token_usage(self):

        self.budget.reserve_llm_request(400)

        self.budget.record_usage(
            input_tokens=200,
            output_tokens=100,
            total_tokens=350,
            thinking_tokens=50
        )

        self.assertEqual(self.budget.total_tokens, 350)
        self.assertEqual(self.budget.thinking_tokens, 50)

    def test_estimated_token_limit(self):

        with self.assertRaises(BudgetExceeded):
            self.budget.reserve_llm_request(1001)

        self.assertEqual(self.budget.llm_requests, 0)

    def test_actual_token_limit(self):

        self.budget.reserve_llm_request(900)

        with self.assertRaises(BudgetExceeded):

            self.budget.record_usage(
                input_tokens=800,
                output_tokens=300,
                total_tokens=1100
            )

        self.assertEqual(self.budget.total_tokens, 1100)

    def test_duration_limit(self):

        self.budget.started_at -= 61

        with self.assertRaises(BudgetExceeded):
            self.budget.reserve_tool_call()

        with self.assertRaises(BudgetExceeded):
            self.budget.reserve_llm_request(100)

    def test_invalid_usage(self):

        self.budget.reserve_llm_request(100)

        with self.assertRaises(ValueError):
            self.budget.record_usage(-1, 0, 0)

    def test_summary(self):

        self.budget.reserve_llm_request(500)
        self.budget.reserve_tool_call()
        self.budget.record_usage(200, 100, 300)

        summary = self.budget.summary()

        self.assertEqual(summary["llm_requests"], 1)
        self.assertEqual(summary["tool_calls"], 1)
        self.assertEqual(summary["remaining_tokens"], 700)
        self.assertEqual(summary["remaining_llm_requests"], 1)
        self.assertEqual(summary["remaining_tool_calls"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
