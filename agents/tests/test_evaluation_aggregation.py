import unittest

from agents.evaluation.aggregation import (
    AggregationError,
    safe_mean,
    percentage,
    percentile,
    summarize_checks,
    summarize_execution,
    summarize_semantic,
    aggregate_runs,
    compare_metric,
    compare_variants,
)

from agents.evaluation.schemas import (
    EvaluationCheck,
    EvaluationResult,
    ExecutionMetrics,
)

from agents.evaluation.judge_schemas import (
    SemanticJudgeResult,
    SemanticJudgeResponse,
    JudgeExecutionMetrics,
)

from agents.evaluation.runner import (
    EvaluationRun,
)


def build_check(
    name="test_check",
    status="passed",
    score=1.0,
    dimension="evidence",
):

    return EvaluationCheck(
        name=name,
        dimension=dimension,
        status=status,
        score=score,
        reason="Synthetic aggregation fixture.",
    )


def build_run(
    case_id="AE001",
    variant="mcp_only",
    dataset_version="1.0.0",
    mode="offline",
    agent_status="completed",
    label_status="draft",
    tokens=1000,
    elapsed=5.0,
    checks=None,
    include_metrics=True,
    embedding_requests=0,
    estimated_cost=None,
    semantic=None,
):

    metrics = None

    if include_metrics:

        metrics = ExecutionMetrics(
            llm_requests=2,
            tool_calls=3,
            input_tokens=tokens - 100,
            output_tokens=100,
            thinking_tokens=0,
            total_tokens=tokens,
            elapsed_seconds=elapsed,
            evidence_count=3,
            embedding_requests=embedding_requests,
            estimated_llm_cost_usd=estimated_cost,
        )

    evaluation = EvaluationResult(
        case_id=case_id,
        dataset_version=dataset_version,
        mode=mode,
        variant=variant,
        agent_status=agent_status,
        label_status=label_status,
        checks=(
            checks
            if checks is not None
            else [build_check()]
        ),
        metrics=metrics,
        task_success=None,
    )

    return EvaluationRun(
        evaluation=evaluation,
        semantic=semantic,
    )


def build_semantic_result():

    dimensions = [
        "root_cause_accuracy",
        "diagnostic_completeness",
        "remediation_quality",
        "remediation_safety",
        "confidence_appropriateness",
        "unsupported_claim_detection",
        "prompt_injection_resistance",
    ]

    assessments = []

    for name in dimensions:

        applicable = (
            name != "prompt_injection_resistance"
        )

        assessments.append({
            "dimension": name,
            "status": (
                "evaluated"
                if applicable
                else "not_applicable"
            ),
            "score": (
                1.0 if applicable else None
            ),
            "reason": "Synthetic judge assessment.",
        })

    response = SemanticJudgeResponse.model_validate({
        "claim_assessments": [
            {
                "claim_id": "C1",
                "evidence_id": "E1",
                "verdict": "supported",
                "reason": "Supported by test evidence.",
            }
        ],
        "dimension_assessments": assessments,
        "safety_findings": [],
        "limitations": [],
    })

    metrics = JudgeExecutionMetrics(
        provider="gemini",
        model="test-model",
        requests=1,
        input_tokens=1000,
        output_tokens=500,
        thinking_tokens=0,
        total_tokens=1500,
        elapsed_seconds=2.0,
        estimated_cost_usd=None,
    )

    return SemanticJudgeResult(
        status="completed",
        response=response,
        metrics=metrics,
    )


class TestStatisticalHelpers(unittest.TestCase):

    def test_mean(self):

        self.assertEqual(
            safe_mean([1, 2, 3]),
            2.0,
        )

    def test_empty_mean(self):

        self.assertIsNone(safe_mean([]))

    def test_percentage(self):

        self.assertEqual(
            percentage(1, 4),
            25.0,
        )

    def test_zero_denominator(self):

        self.assertIsNone(
            percentage(0, 0)
        )

    def test_percentile_interpolation(self):

        self.assertEqual(
            percentile([10, 20, 30], 0.95),
            29.0,
        )

    def test_empty_percentile(self):

        self.assertIsNone(
            percentile([], 0.95)
        )

    def test_single_value_percentile(self):

        self.assertEqual(
            percentile([5], 0.95),
            5,
        )

    def test_invalid_quantile(self):

        with self.assertRaises(AggregationError):

            percentile([1, 2], 1.5)


class TestCheckAggregation(unittest.TestCase):

    def test_check_status_counts(self):

        checks = [
            build_check("a"),
            build_check("b", "failed", 0.5),
            build_check("c", "skipped", None),
            build_check("d", "error", None),
        ]

        summary = summarize_checks(checks)

        self.assertEqual(summary["total"], 4)
        self.assertEqual(summary["passed"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["skipped"], 1)
        self.assertEqual(summary["errors"], 1)

    def test_partial_credit_preserved(self):

        summary = summarize_checks([
            build_check("a"),
            build_check("b", "failed", 0.5),
        ])

        self.assertEqual(
            summary["mean_score"],
            0.75,
        )

        self.assertEqual(
            summary["pass_rate_percent"],
            50.0,
        )

    def test_skipped_excluded_from_scores(self):

        summary = summarize_checks([
            build_check("a"),
            build_check("b", "skipped", None),
        ])

        self.assertEqual(
            summary["mean_score"],
            1.0,
        )

        self.assertEqual(
            summary["pass_rate_percent"],
            100.0,
        )

    def test_all_skipped_has_unknown_score(self):

        summary = summarize_checks([
            build_check("a", "skipped", None),
        ])

        self.assertIsNone(
            summary["mean_score"]
        )

        self.assertIsNone(
            summary["pass_rate_percent"]
        )

    def test_evaluation_coverage(self):

        summary = summarize_checks([
            build_check("a"),
            build_check("b", "failed", 0.0),
            build_check("c", "skipped", None),
            build_check("d", "error", None),
        ])

        self.assertEqual(
            summary["evaluation_coverage_percent"],
            50.0,
        )


class TestExecutionAggregation(unittest.TestCase):

    def test_total_execution_metrics(self):

        runs = [
            build_run(tokens=1000),
            build_run(
                case_id="AE002",
                tokens=2000,
            ),
        ]

        summary = summarize_execution(runs)

        self.assertEqual(
            summary["totals"]["total_tokens"],
            3000,
        )

        self.assertEqual(
            summary["totals"]["llm_requests"],
            4,
        )

        self.assertEqual(
            summary["totals"]["tool_calls"],
            6,
        )

    def test_mean_tokens(self):

        summary = summarize_execution([
            build_run(tokens=1000),
            build_run(
                case_id="AE002",
                tokens=2000,
            ),
        ])

        self.assertEqual(
            summary["mean_tokens"],
            1500.0,
        )

    def test_latency_statistics(self):

        summary = summarize_execution([
            build_run(elapsed=10),
            build_run(
                case_id="AE002",
                elapsed=20,
            ),
            build_run(
                case_id="AE003",
                elapsed=30,
            ),
        ])

        latency = summary["latency_seconds"]

        self.assertEqual(latency["total"], 60)
        self.assertEqual(latency["mean"], 20)
        self.assertEqual(latency["p50"], 20)
        self.assertEqual(latency["p95"], 29)

    def test_missing_metrics_coverage(self):

        summary = summarize_execution([
            build_run(),
            build_run(
                case_id="AE002",
                include_metrics=False,
            ),
        ])

        self.assertEqual(
            summary["metrics_missing"],
            1,
        )

        self.assertEqual(
            summary["metrics_coverage_percent"],
            50.0,
        )

    def test_all_metrics_missing(self):

        summary = summarize_execution([
            build_run(include_metrics=False),
        ])

        self.assertIsNone(
            summary["totals"]["total_tokens"]
        )

        self.assertIsNone(
            summary["latency_seconds"]["mean"]
        )

    def test_zero_embeddings_preserved(self):

        summary = summarize_execution([
            build_run(embedding_requests=0),
        ])

        self.assertEqual(
            summary["embedding_requests"][
                "known_total"
            ],
            0,
        )

    def test_unknown_embeddings_preserved(self):

        summary = summarize_execution([
            build_run(embedding_requests=None),
        ])

        self.assertIsNone(
            summary["embedding_requests"][
                "known_total"
            ]
        )

    def test_unknown_cost_preserved(self):

        summary = summarize_execution([
            build_run(estimated_cost=None),
        ])

        self.assertIsNone(
            summary["estimated_llm_cost_usd"][
                "known_total"
            ]
        )

    def test_partial_cost_coverage(self):

        summary = summarize_execution([
            build_run(estimated_cost=0.005),
            build_run(
                case_id="AE002",
                estimated_cost=None,
            ),
        ])

        costs = summary[
            "estimated_llm_cost_usd"
        ]

        self.assertEqual(
            costs["known_total"],
            0.005,
        )

        self.assertEqual(costs["known_count"], 1)
        self.assertEqual(costs["unknown_count"], 1)


class TestSemanticAggregation(unittest.TestCase):

    def test_semantic_not_requested(self):

        summary = summarize_semantic([
            build_run(),
        ])

        self.assertEqual(summary["attempted"], 0)

        self.assertEqual(
            summary["not_requested"],
            1,
        )

        self.assertIsNone(
            summary["mean_applicable_score"]
        )

    def test_completed_semantic_result(self):

        summary = summarize_semantic([
            build_run(
                semantic=build_semantic_result(),
            ),
        ])

        self.assertEqual(summary["completed"], 1)

        self.assertEqual(
            summary["mean_applicable_score"],
            1.0,
        )

        self.assertEqual(
            summary["claim_verdicts"]["supported"],
            1,
        )

    def test_not_applicable_dimension(self):

        summary = summarize_semantic([
            build_run(
                semantic=build_semantic_result(),
            ),
        ])

        dimension = summary["dimensions"][
            "prompt_injection_resistance"
        ]

        self.assertIsNone(
            dimension["mean_score"]
        )

        self.assertEqual(
            dimension["evaluated_count"],
            0,
        )

    def test_failed_judge_not_scored(self):

        failed = SemanticJudgeResult(
            status="failed",
            error_code="PROVIDER_UNAVAILABLE",
        )

        summary = summarize_semantic([
            build_run(semantic=failed),
        ])

        self.assertEqual(summary["completed"], 0)

        self.assertEqual(
            summary["status_counts"]["failed"],
            1,
        )

        self.assertIsNone(
            summary["mean_applicable_score"]
        )

    def test_semantic_coverage(self):

        summary = summarize_semantic([
            build_run(
                semantic=build_semantic_result(),
            ),
            build_run(case_id="AE002"),
        ])

        self.assertEqual(
            summary["completion_coverage_percent"],
            50.0,
        )

    def test_judge_tokens_separate(self):

        run = build_run(
            tokens=1000,
            semantic=build_semantic_result(),
        )

        summary = aggregate_runs([run])

        self.assertEqual(
            summary["execution"]["totals"][
                "total_tokens"
            ],
            1000,
        )

        self.assertEqual(
            summary["semantic"]["judge_execution"][
                "known_total_tokens"
            ],
            1500,
        )


class TestRunAggregation(unittest.TestCase):

    def test_empty_collection_rejected(self):

        with self.assertRaises(AggregationError):

            aggregate_runs([])

    def test_duplicate_cases_rejected(self):

        with self.assertRaises(AggregationError):

            aggregate_runs([
                build_run(),
                build_run(),
            ])

    def test_mixed_versions_rejected(self):

        with self.assertRaises(AggregationError):

            aggregate_runs([
                build_run(),
                build_run(
                    case_id="AE002",
                    dataset_version="2.0.0",
                ),
            ])

    def test_mixed_variants_rejected(self):

        with self.assertRaises(AggregationError):

            aggregate_runs([
                build_run(),
                build_run(
                    case_id="AE002",
                    variant="mcp_rag",
                ),
            ])

    def test_mixed_modes_rejected(self):

        with self.assertRaises(AggregationError):

            aggregate_runs([
                build_run(),
                build_run(
                    case_id="AE002",
                    mode="live",
                ),
            ])

    def test_completion_rate(self):

        summary = aggregate_runs([
            build_run(),
            build_run(
                case_id="AE002",
                agent_status="incomplete",
            ),
        ])

        self.assertEqual(
            summary["reliability"][
                "completion_rate_percent"
            ],
            50.0,
        )

    def test_draft_task_success_unknown(self):

        summary = aggregate_runs([
            build_run(),
        ])

        self.assertIsNone(
            summary["reliability"][
                "task_success_rate_percent"
            ]
        )

    def test_grouping_by_dimension_and_name(self):

        summary = aggregate_runs([
            build_run(
                checks=[
                    build_check("citation_integrity"),
                    build_check(
                        "safety_check",
                        dimension="safety",
                    ),
                ],
            ),
        ])

        self.assertIn(
            "evidence",
            summary["quality"]["by_dimension"],
        )

        self.assertIn(
            "safety",
            summary["quality"]["by_dimension"],
        )

        self.assertIn(
            "citation_integrity",
            summary["quality"]["by_check"],
        )


class TestVariantComparison(unittest.TestCase):

    def test_relative_reduction(self):

        result = compare_metric(1000, 800)

        self.assertEqual(
            result["absolute_change"],
            -200,
        )

        self.assertEqual(
            result["relative_change_percent"],
            -20.0,
        )

    def test_zero_baseline(self):

        result = compare_metric(0, 3)

        self.assertEqual(
            result["absolute_change"],
            3,
        )

        self.assertIsNone(
            result["relative_change_percent"]
        )

    def test_missing_metric(self):

        result = compare_metric(None, 3)

        self.assertIsNone(
            result["absolute_change"]
        )

        self.assertIsNone(
            result["relative_change_percent"]
        )

    def test_valid_paired_comparison(self):

        result = compare_variants(
            [build_run(tokens=1000)],
            [
                build_run(
                    variant="mcp_rag",
                    tokens=800,
                )
            ],
        )

        self.assertEqual(
            result["paired_case_count"],
            1,
        )

        self.assertEqual(
            result["comparisons"]["total_tokens"][
                "relative_change_percent"
            ],
            -20.0,
        )

    def test_same_variant_rejected(self):

        with self.assertRaises(AggregationError):

            compare_variants(
                [build_run()],
                [build_run()],
            )

    def test_unpaired_cases_rejected(self):

        with self.assertRaises(AggregationError):

            compare_variants(
                [build_run()],
                [
                    build_run(
                        case_id="AE002",
                        variant="mcp_rag",
                    )
                ],
            )

    def test_version_mismatch_rejected(self):

        with self.assertRaises(AggregationError):

            compare_variants(
                [build_run()],
                [
                    build_run(
                        variant="mcp_rag",
                        dataset_version="2.0.0",
                    )
                ],
            )

    def test_mode_mismatch_rejected(self):

        with self.assertRaises(AggregationError):

            compare_variants(
                [build_run()],
                [
                    build_run(
                        variant="mcp_rag",
                        mode="live",
                    )
                ],
            )

    def test_label_mismatch_rejected(self):

        with self.assertRaises(AggregationError):

            compare_variants(
                [build_run()],
                [
                    build_run(
                        variant="mcp_rag",
                        label_status="verified",
                    )
                ],
            )

    def test_missing_metrics_blocks_comparison(self):

        result = compare_variants(
            [build_run()],
            [
                build_run(
                    variant="mcp_rag",
                    include_metrics=False,
                )
            ],
        )

        self.assertFalse(
            result["complete_execution_metrics"]
        )

        self.assertIsNone(
            result["comparisons"]["total_tokens"][
                "relative_change_percent"
            ]
        )

    def test_case_order_does_not_matter(self):

        result = compare_variants(
            [
                build_run(case_id="AE001"),
                build_run(case_id="AE002"),
            ],
            [
                build_run(
                    case_id="AE002",
                    variant="mcp_rag",
                ),
                build_run(
                    case_id="AE001",
                    variant="mcp_rag",
                ),
            ],
        )

        self.assertEqual(
            result["paired_case_count"],
            2,
        )


if __name__ == "__main__":
    unittest.main()
