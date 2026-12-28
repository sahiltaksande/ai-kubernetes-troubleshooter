import unittest

from copy import deepcopy
from types import SimpleNamespace

from agents.budget import InvestigationBudget

from agents.configuration.agent_settings import (
    AgentSettings,
)

from agents.costing.usage import (
    normalize_gemini_usage,
)

from agents.costing.investigation_cost import (
    summarize_investigation_cost,
)

from agents.costing.evaluation_cost import (
    extract_estimated_llm_cost,
)

from agents.evaluation.runner import (
    extract_execution_metrics,
    EvaluationRunnerError,
)


PROVIDER = "gemini"
MODEL = "gemini-3.5-flash-lite"


def make_usage(**overrides):

    values = {
        "prompt_token_count": 1000,
        "candidates_token_count": 200,
        "thoughts_token_count": 100,
        "total_token_count": 1300,
    }

    values.update(overrides)

    return SimpleNamespace(**values)


def make_budget():

    return InvestigationBudget(
        limits=AgentSettings(
            max_llm_requests=5,
            max_tool_calls=10,
            max_total_tokens=30000,
            max_duration_seconds=60,
        )
    )


def make_complete_budget():

    budget = make_budget()

    budget.reserve_llm_request(15000)

    budget.record_usage(
        input_tokens=10000,
        output_tokens=1000,
        thinking_tokens=500,
        total_tokens=11500,
    )

    return budget


def summarize(budget, model=MODEL):

    return summarize_investigation_cost(
        budget,
        provider=PROVIDER,
        model=model,
    )


def make_metrics(budget=None):

    if budget is None:
        budget = make_complete_budget()

    return {
        **budget.summary(),
        "cost": summarize(budget),
    }


class TestGeminiUsageNormalization(unittest.TestCase):

    def test_complete_usage(self):

        result = normalize_gemini_usage(
            make_usage()
        )

        self.assertEqual(result.input_tokens, 1000)
        self.assertEqual(result.output_tokens, 200)
        self.assertEqual(result.thinking_tokens, 100)
        self.assertEqual(result.total_tokens, 1300)

    def test_missing_metadata(self):

        self.assertIsNone(
            normalize_gemini_usage(None)
        )

    def test_missing_required_fields(self):

        for field in (
            "prompt_token_count",
            "candidates_token_count",
            "total_token_count",
        ):

            with self.subTest(field=field):

                self.assertIsNone(
                    normalize_gemini_usage(
                        make_usage(**{field: None})
                    )
                )

    def test_missing_thinking_reconciled(self):

        result = normalize_gemini_usage(
            make_usage(
                thoughts_token_count=None,
                total_token_count=1200,
            )
        )

        self.assertEqual(result.thinking_tokens, 0)

    def test_missing_thinking_unreconciled(self):

        self.assertIsNone(
            normalize_gemini_usage(
                make_usage(
                    thoughts_token_count=None,
                )
            )
        )

    def test_invalid_token_types(self):

        for value in (
            True,
            -1,
            100.5,
            "100",
        ):

            with self.subTest(value=value):

                self.assertIsNone(
                    normalize_gemini_usage(
                        make_usage(
                            prompt_token_count=value,
                        )
                    )
                )

    def test_invalid_thinking_tokens(self):

        for value in (
            True,
            -1,
            100.5,
            "100",
        ):

            with self.subTest(value=value):

                self.assertIsNone(
                    normalize_gemini_usage(
                        make_usage(
                            thoughts_token_count=value,
                        )
                    )
                )

    def test_total_mismatch(self):

        self.assertIsNone(
            normalize_gemini_usage(
                make_usage(total_token_count=1500)
            )
        )

    def test_zero_usage(self):

        result = normalize_gemini_usage(
            make_usage(
                prompt_token_count=0,
                candidates_token_count=0,
                thoughts_token_count=None,
                total_token_count=0,
            )
        )

        self.assertEqual(result.total_tokens, 0)
        self.assertEqual(result.thinking_tokens, 0)


class TestInvestigationCost(unittest.TestCase):

    def test_no_usage(self):

        result = summarize(make_budget())

        self.assertEqual(
            result["status"],
            "no_usage",
        )

        self.assertEqual(
            result["estimated_llm_cost_usd"],
            0.0,
        )

    def test_complete_usage(self):

        result = summarize(
            make_complete_budget()
        )

        self.assertEqual(
            result["status"],
            "estimated",
        )

        self.assertEqual(
            result["estimated_llm_cost_usd"],
            0.00675,
        )

    def test_cost_breakdown(self):

        result = summarize(
            make_complete_budget()
        )

        breakdown = result["breakdown"]

        self.assertEqual(
            breakdown["input_cost_usd"],
            0.003,
        )

        self.assertEqual(
            breakdown["output_cost_usd"],
            0.0025,
        )

        self.assertEqual(
            breakdown["thinking_cost_usd"],
            0.00125,
        )

    def test_unknown_model(self):

        result = summarize(
            make_complete_budget(),
            model="unknown-model",
        )

        self.assertEqual(result["status"], "unknown")

        self.assertIsNone(
            result["estimated_llm_cost_usd"]
        )

    def test_missing_response(self):

        budget = make_complete_budget()

        budget.reserve_llm_request(1000)

        result = summarize(budget)

        self.assertEqual(
            result["reason"],
            "INCOMPLETE_TOKEN_USAGE",
        )

        self.assertIsNone(
            result["estimated_llm_cost_usd"]
        )

    def test_incomplete_usage(self):

        budget = make_budget()

        budget.reserve_llm_request(1000)

        budget.record_usage(
            500,
            100,
            600,
            usage_complete=False,
        )

        result = summarize(budget)

        self.assertEqual(result["status"], "unknown")

    def test_unreconciled_usage(self):

        budget = make_budget()

        budget.reserve_llm_request(1000)

        budget.record_usage(500, 100, 700)

        result = summarize(budget)

        self.assertIsNone(
            result["estimated_llm_cost_usd"]
        )

    def test_multiple_requests(self):

        budget = make_budget()

        for _ in range(2):

            budget.reserve_llm_request(2000)

            budget.record_usage(
                1000,
                200,
                1200,
            )

        result = summarize(budget)

        self.assertEqual(
            result["estimated_llm_cost_usd"],
            0.0016,
        )

    def test_budget_not_mutated(self):

        budget = make_complete_budget()

        before = (
            budget.llm_requests,
            budget.total_tokens,
            budget.complete_usage_requests,
        )

        summarize(budget)

        after = (
            budget.llm_requests,
            budget.total_tokens,
            budget.complete_usage_requests,
        )

        self.assertEqual(before, after)


class TestEvaluationCost(unittest.TestCase):

    def test_historical_metrics(self):

        self.assertIsNone(
            extract_estimated_llm_cost({})
        )

    def test_complete_estimate(self):

        self.assertEqual(
            extract_estimated_llm_cost(
                make_metrics()
            ),
            0.00675,
        )

    def test_zero_usage(self):

        self.assertEqual(
            extract_estimated_llm_cost(
                make_metrics(make_budget())
            ),
            0.0,
        )

    def test_unknown_usage(self):

        budget = make_budget()

        budget.reserve_llm_request(1000)

        self.assertIsNone(
            extract_estimated_llm_cost(
                make_metrics(budget)
            )
        )

    def test_invalid_metadata_type(self):

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost({
                "cost": [],
            })

    def test_invalid_status(self):

        metrics = make_metrics()

        metrics["cost"]["status"] = "invalid"

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_invalid_cost_values(self):

        for value in (
            -1,
            True,
            "0.00675",
            None,
            float("nan"),
            float("inf"),
        ):

            with self.subTest(value=value):

                metrics = make_metrics()

                metrics["cost"][
                    "estimated_llm_cost_usd"
                ] = value

                with self.assertRaises(ValueError):

                    extract_estimated_llm_cost(metrics)

    def test_invalid_currency(self):

        metrics = make_metrics()

        metrics["cost"]["currency"] = "INR"

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_invalid_basis(self):

        metrics = make_metrics()

        metrics["cost"]["basis"] = "actual_billing"

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_unknown_status_with_cost(self):

        metrics = make_metrics()

        metrics["cost"]["status"] = "unknown"

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_incomplete_usage(self):

        metrics = make_metrics()

        metrics["usage_complete"] = False

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_inconsistent_request_counts(self):

        metrics = make_metrics()

        metrics["complete_usage_requests"] = 0

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_missing_breakdown(self):

        metrics = make_metrics()

        metrics["cost"]["breakdown"] = None

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_breakdown_mismatch(self):

        metrics = make_metrics()

        metrics["cost"]["breakdown"][
            "total_cost_usd"
        ] = 0.001

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_invalid_zero_usage(self):

        metrics = make_metrics(make_budget())

        metrics["llm_requests"] = 1

        with self.assertRaises(ValueError):

            extract_estimated_llm_cost(metrics)

    def test_metrics_not_mutated(self):

        metrics = make_metrics()

        original = deepcopy(metrics)

        extract_estimated_llm_cost(metrics)

        self.assertEqual(metrics, original)

    def test_runner_integration(self):

        result = {
            "evidence": [],
            "metrics": make_metrics(),
        }

        execution = extract_execution_metrics(
            result
        )

        self.assertEqual(
            execution.estimated_llm_cost_usd,
            0.00675,
        )

    def test_runner_rejects_invalid_cost(self):

        result = {
            "evidence": [],
            "metrics": make_metrics(),
        }

        result["metrics"]["cost"][
            "estimated_llm_cost_usd"
        ] = -1

        with self.assertRaises(EvaluationRunnerError):

            extract_execution_metrics(result)


if __name__ == "__main__":

    unittest.main()
