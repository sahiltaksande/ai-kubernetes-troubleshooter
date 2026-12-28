import unittest

from types import SimpleNamespace

from agents.costing.combined_cost import (
    validate_cost,
    combine_costs,
    extract_embedding_cost,
    summarize_costs,
)

from agents.costing.aggregation import (
    summarize_evaluation_costs,
)

from agents.evaluation.runner import (
    extract_execution_metrics,
    EvaluationRunnerError,
)


def build_rag_metrics(**overrides):

    metrics = {
        "status": "completed",
        "embedding_requests": 1,
        "embedding_api_attempts": 1,
        "embedding_input_tokens": 1000,
        "estimated_embedding_cost_usd": 0.0002,
    }

    metrics.update(overrides)

    return metrics


def build_result():

    return {
        "evidence": [],
        "metrics": {
            "llm_requests": 0,
            "tool_calls": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "thinking_tokens": 0,
            "total_tokens": 0,
            "elapsed_seconds": 1.0,
            "usage_complete": True,
            "cost": {
                "status": "no_usage",
                "currency": "USD",
                "basis": "standard_uncached_list_price",
                "estimated_llm_cost_usd": 0.0,
            },
            "rag": build_rag_metrics(),
        },
    }


def build_run(
    llm=0.00675,
    embedding=0.0002,
    judge=None,
    semantic=False,
):

    return SimpleNamespace(
        evaluation=SimpleNamespace(
            metrics=SimpleNamespace(
                estimated_llm_cost_usd=llm,
                estimated_embedding_cost_usd=embedding,
                embedding_input_tokens=1000,
            )
        ),
        semantic=(
            SimpleNamespace(
                metrics=SimpleNamespace(
                    estimated_cost_usd=judge
                )
            )
            if semantic
            else None
        ),
    )


class TestCombinedCost(unittest.TestCase):

    def test_valid_cost(self):

        self.assertEqual(
            validate_cost(0.001),
            0.001,
        )

    def test_unknown_cost(self):

        self.assertIsNone(
            validate_cost(None)
        )

    def test_invalid_costs(self):

        for value in (
            True,
            False,
            -1,
            "0.01",
            float("nan"),
            float("inf"),
            float("-inf"),
            [],
            {},
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    validate_cost(value)

    def test_investigation_cost(self):

        self.assertEqual(
            combine_costs(0.00675, 0.0002),
            0.00695,
        )

    def test_evaluated_run_cost(self):

        self.assertEqual(
            combine_costs(
                0.00675,
                0.0002,
                0.00315,
            ),
            0.0101,
        )

    def test_unknown_component(self):

        self.assertIsNone(
            combine_costs(0.00675, None)
        )

    def test_zero_cost(self):

        self.assertEqual(
            combine_costs(0.0, 0.0),
            0.0,
        )

    def test_decimal_precision(self):

        self.assertEqual(
            combine_costs(0.1, 0.2),
            0.3,
        )

    def test_complete_summary(self):

        summary = summarize_costs([
            0.001,
            0.002,
            0.0,
        ])

        self.assertTrue(summary["complete"])

        self.assertEqual(
            summary["total"],
            0.003,
        )

        self.assertEqual(
            summary["known_count"],
            3,
        )

    def test_partial_summary(self):

        summary = summarize_costs([
            0.001,
            None,
        ])

        self.assertFalse(summary["complete"])

        self.assertIsNone(summary["total"])

        self.assertEqual(
            summary["known_total"],
            0.001,
        )

        self.assertEqual(
            summary["unknown_count"],
            1,
        )

    def test_all_unknown_summary(self):

        summary = summarize_costs([
            None,
            None,
        ])

        self.assertIsNone(
            summary["known_total"]
        )

        self.assertIsNone(summary["total"])

        self.assertEqual(
            summary["unknown_count"],
            2,
        )

    def test_empty_summary(self):

        summary = summarize_costs([])

        self.assertEqual(
            summary["known_count"],
            0,
        )

        self.assertIsNone(summary["total"])


class TestEmbeddingCostExtraction(unittest.TestCase):

    def extract(self, **overrides):

        return extract_embedding_cost({
            "rag": build_rag_metrics(
                **overrides
            )
        })

    def test_completed_retrieval(self):

        self.assertEqual(
            self.extract(),
            0.0002,
        )

    def test_partial_retrieval(self):

        self.assertEqual(
            self.extract(status="partial"),
            0.0002,
        )

    def test_no_results_retrieval(self):

        self.assertEqual(
            self.extract(status="no_results"),
            0.0002,
        )

    def test_historical_missing_rag(self):

        self.assertIsNone(
            extract_embedding_cost({})
        )

    def test_historical_missing_cost(self):

        self.assertIsNone(
            self.extract(
                estimated_embedding_cost_usd=None
            )
        )

    def test_disabled_rag(self):

        self.assertEqual(
            extract_embedding_cost({
                "rag": {
                    "status": "disabled",
                    "embedding_requests": 0,
                }
            }),
            0.0,
        )

    def test_disabled_nonzero_cost(self):

        with self.assertRaises(ValueError):

            self.extract(
                status="disabled",
                embedding_requests=0,
            )

    def test_disabled_nonzero_requests(self):

        with self.assertRaises(ValueError):

            self.extract(status="disabled")

    def test_disabled_nonzero_tokens(self):

        with self.assertRaises(ValueError):

            self.extract(
                status="disabled",
                embedding_requests=0,
                embedding_api_attempts=0,
                estimated_embedding_cost_usd=0.0,
                embedding_input_tokens=1000,
            )

    def test_invalid_request_count(self):

        with self.assertRaises(ValueError):

            self.extract(
                embedding_requests=2
            )

    def test_retry_with_claimed_cost(self):

        with self.assertRaises(ValueError):

            self.extract(
                embedding_api_attempts=2
            )

    def test_missing_tokens_with_cost(self):

        with self.assertRaises(ValueError):

            self.extract(
                embedding_input_tokens=None
            )

    def test_boolean_tokens(self):

        with self.assertRaises(ValueError):

            self.extract(
                embedding_input_tokens=True
            )

    def test_failed_retrieval_with_cost(self):

        with self.assertRaises(ValueError):

            self.extract(status="failed")

    def test_timeout_unknown_cost(self):

        self.assertIsNone(
            self.extract(
                status="timeout",
                estimated_embedding_cost_usd=None,
            )
        )

    def test_invalid_rag_structure(self):

        with self.assertRaises(ValueError):

            extract_embedding_cost({
                "rag": []
            })


class TestEvaluationCostIntegration(unittest.TestCase):

    def test_runner_extracts_combined_cost(self):

        metrics = extract_execution_metrics(
            build_result()
        )

        self.assertEqual(
            metrics.estimated_llm_cost_usd,
            0.0,
        )

        self.assertEqual(
            metrics.embedding_input_tokens,
            1000,
        )

        self.assertEqual(
            metrics.estimated_embedding_cost_usd,
            0.0002,
        )

        self.assertEqual(
            metrics.estimated_investigation_cost_usd,
            0.0002,
        )

    def test_runner_historical_compatibility(self):

        result = build_result()

        result["metrics"].pop("cost")

        result["metrics"].pop("rag")

        metrics = extract_execution_metrics(
            result
        )

        self.assertIsNone(
            metrics.estimated_llm_cost_usd
        )

        self.assertIsNone(
            metrics.estimated_embedding_cost_usd
        )

        self.assertIsNone(
            metrics.estimated_investigation_cost_usd
        )

    def test_runner_rejects_invalid_cost(self):

        result = build_result()

        result["metrics"]["rag"][
            "estimated_embedding_cost_usd"
        ] = -1

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(result)

    def test_runner_rejects_invalid_tokens(self):

        result = build_result()

        result["metrics"]["rag"][
            "embedding_input_tokens"
        ] = True

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(result)

    def test_complete_aggregation(self):

        summary = summarize_evaluation_costs([
            build_run(
                judge=0.00315,
                semantic=True,
            ),
            build_run(
                llm=0.003,
                embedding=0.0001,
            ),
        ])

        self.assertEqual(
            summary["investigation_cost_usd"]["total"],
            0.01005,
        )

        self.assertEqual(
            summary["evaluated_run_cost_usd"]["total"],
            0.0132,
        )

    def test_partial_aggregation(self):

        summary = summarize_evaluation_costs([
            build_run(),
            build_run(embedding=None),
        ])

        cost = summary["investigation_cost_usd"]

        self.assertIsNone(cost["total"])

        self.assertEqual(
            cost["known_total"],
            0.00695,
        )

    def test_unknown_judge_cost(self):

        summary = summarize_evaluation_costs([
            build_run(semantic=True),
        ])

        self.assertEqual(
            summary["investigation_cost_usd"]["total"],
            0.00695,
        )

        self.assertIsNone(
            summary["evaluated_run_cost_usd"]["total"]
        )

    def test_judge_not_requested(self):

        summary = summarize_evaluation_costs([
            build_run(),
        ])

        self.assertEqual(
            summary["judge_cost_usd"]["total"],
            0.0,
        )

    def test_missing_execution_metrics(self):

        run = build_run()

        run.evaluation.metrics = None

        summary = summarize_evaluation_costs([
            run
        ])

        self.assertIsNone(
            summary["investigation_cost_usd"]["total"]
        )

        self.assertEqual(
            summary["llm_cost_usd"]["unknown_count"],
            1,
        )

    def test_missing_judge_metrics(self):

        run = build_run(semantic=True)

        run.semantic.metrics = None

        summary = summarize_evaluation_costs([
            run
        ])

        self.assertIsNone(
            summary["judge_cost_usd"]["total"]
        )

    def test_embedding_token_aggregation(self):

        summary = summarize_evaluation_costs([
            build_run(),
            build_run(),
        ])

        self.assertEqual(
            summary["embedding_input_tokens"]["known_total"],
            2000,
        )

        self.assertEqual(
            summary["embedding_input_tokens"]["unknown_count"],
            0,
        )


if __name__ == "__main__":

    unittest.main()
