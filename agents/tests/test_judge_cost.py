import unittest

from dataclasses import replace
from unittest.mock import patch

from agents.evaluation.judge_budget import (
    JudgeBudget,
    JudgeBudgetExceeded,
)

from agents.evaluation.settings import (
    JudgeSettings,
)

from agents.costing.judge_cost import (
    estimate_judge_cost,
)


class TestJudgeCost(unittest.TestCase):

    def setUp(self):

        self.budget = JudgeBudget(
            settings=JudgeSettings()
        )

    def record(self, **overrides):

        values = {
            "input_tokens": 3000,
            "output_tokens": 700,
            "thinking_tokens": 200,
            "total_tokens": 3900,
        }

        values.update(overrides)

        self.budget.record_usage(**values)

    def test_no_requests(self):

        self.assertEqual(
            estimate_judge_cost(self.budget),
            0.0,
        )

    def test_reserved_request_without_usage(self):

        self.budget.reserve_request(5000)

        self.assertIsNone(
            estimate_judge_cost(self.budget)
        )

    def test_complete_usage(self):

        self.budget.reserve_request(5000)

        self.record()

        self.assertEqual(
            estimate_judge_cost(self.budget),
            0.00315,
        )

    def test_zero_thinking_tokens(self):

        self.budget.reserve_request(5000)

        self.record(
            thinking_tokens=0,
            total_tokens=3700,
        )

        self.assertEqual(
            estimate_judge_cost(self.budget),
            0.00265,
        )

    def test_missing_thinking_reconciled(self):

        self.budget.reserve_request(5000)

        self.record(
            thinking_tokens=None,
            total_tokens=3700,
        )

        self.assertEqual(
            estimate_judge_cost(self.budget),
            0.00265,
        )

    def test_missing_thinking_unreconciled(self):

        self.budget.reserve_request(5000)

        self.record(
            thinking_tokens=None,
        )

        self.assertIsNone(
            estimate_judge_cost(self.budget)
        )

    def test_missing_input_tokens(self):

        self.budget.reserve_request(5000)

        self.record(input_tokens=None)

        self.assertIsNone(
            estimate_judge_cost(self.budget)
        )

    def test_missing_output_tokens(self):

        self.budget.reserve_request(5000)

        self.record(output_tokens=None)

        self.assertIsNone(
            estimate_judge_cost(self.budget)
        )

    def test_missing_total_tokens(self):

        self.budget.reserve_request(5000)

        with self.assertRaises(ValueError):

            self.record(total_tokens=None)

        self.assertIsNone(
            estimate_judge_cost(self.budget)
        )

    def test_inconsistent_total_tokens(self):

        self.budget.reserve_request(5000)

        self.record(total_tokens=4000)

        self.assertIsNone(
            estimate_judge_cost(self.budget)
        )

    def test_budget_overrun_preserves_cost(self):

        self.budget.reserve_request(5000)

        with self.assertRaises(JudgeBudgetExceeded):

            self.record(
                input_tokens=30000,
                output_tokens=3000,
                thinking_tokens=0,
                total_tokens=33000,
            )

        self.assertEqual(
            estimate_judge_cost(self.budget),
            0.0165,
        )

    def test_unavailable_pricing(self):

        self.budget.reserve_request(5000)

        self.record()

        with patch(
            "agents.costing.judge_cost.estimate_llm_cost",
            return_value=None,
        ):

            self.assertIsNone(
                estimate_judge_cost(self.budget)
            )

    def test_multiple_requests_unsupported(self):

        self.budget.reserve_request(5000)

        self.record()

        self.budget.requests = 2

        self.assertIsNone(
            estimate_judge_cost(self.budget)
        )

    def test_zero_token_usage(self):

        self.budget.reserve_request(5000)

        self.record(
            input_tokens=0,
            output_tokens=0,
            thinking_tokens=0,
            total_tokens=0,
        )

        self.assertEqual(
            estimate_judge_cost(self.budget),
            0.0,
        )

    def test_budget_not_mutated(self):

        self.budget.reserve_request(5000)

        self.record()

        before = (
            self.budget.requests,
            self.budget.input_tokens,
            self.budget.output_tokens,
            self.budget.thinking_tokens,
            self.budget.total_tokens,
            self.budget.usage_recorded,
        )

        estimate_judge_cost(self.budget)

        after = (
            self.budget.requests,
            self.budget.input_tokens,
            self.budget.output_tokens,
            self.budget.thinking_tokens,
            self.budget.total_tokens,
            self.budget.usage_recorded,
        )

        self.assertEqual(before, after)


if __name__ == "__main__":

    unittest.main()
