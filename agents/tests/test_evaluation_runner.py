import unittest

from copy import deepcopy
from unittest.mock import AsyncMock, patch

from agents.evaluation.schemas import (
    EvaluationCase,
    EvaluationCheck,
)

from agents.evaluation.runner import (
    EvaluationRunner,
    EvaluationRunnerError,
    extract_execution_metrics,
    evaluate_execution_metrics,
)

from agents.evaluation.judge_schemas import (
    SemanticJudgeResult,
)

from agents.tests.test_evaluation_dataset import (
    make_case,
)

from agents.tests.test_deterministic_evaluation import (
    build_result,
)


def build_investigation():

    result = build_result()

    result["metrics"] = {
        "llm_requests": 4,
        "tool_calls": 2,
        "input_tokens": 3000,
        "output_tokens": 500,
        "thinking_tokens": 0,
        "total_tokens": 3500,
        "elapsed_seconds": 5.5,
        "remaining_tokens": 16500,
        "rag": {
            "embedding_requests": 1,
        },
    }

    return result


class TestExecutionMetrics(unittest.TestCase):

    def setUp(self):

        self.result = build_investigation()

    def test_extract_valid_metrics(self):

        metrics = extract_execution_metrics(
            self.result
        )

        self.assertEqual(
            metrics.total_tokens,
            3500,
        )

        self.assertEqual(
            metrics.llm_requests,
            4,
        )

    def test_evidence_count_extracted(self):

        metrics = extract_execution_metrics(
            self.result
        )

        self.assertEqual(
            metrics.evidence_count,
            len(self.result["evidence"]),
        )

    def test_embedding_requests_extracted(self):

        metrics = extract_execution_metrics(
            self.result
        )

        self.assertEqual(
            metrics.embedding_requests,
            1,
        )

    def test_missing_rag_metrics_allowed(self):

        del self.result["metrics"]["rag"]

        metrics = extract_execution_metrics(
            self.result
        )

        self.assertIsNone(
            metrics.embedding_requests
        )

    def test_cost_remains_unknown(self):

        metrics = extract_execution_metrics(
            self.result
        )

        self.assertIsNone(
            metrics.estimated_llm_cost_usd
        )

    def test_missing_trace_id_allowed(self):

        metrics = extract_execution_metrics(
            self.result
        )

        self.assertIsNone(metrics.trace_id)

    def test_valid_trace_id_preserved(self):

        self.result["trace_id"] = "a" * 32

        metrics = extract_execution_metrics(
            self.result
        )

        self.assertEqual(
            metrics.trace_id,
            "a" * 32,
        )

    def test_missing_metrics_rejected(self):

        del self.result["metrics"]

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_missing_required_metric_rejected(self):

        del self.result["metrics"]["total_tokens"]

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_string_token_count_rejected(self):

        self.result["metrics"]["total_tokens"] = (
            "3500"
        )

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_boolean_token_count_rejected(self):

        self.result["metrics"]["total_tokens"] = True

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_negative_token_count_rejected(self):

        self.result["metrics"]["total_tokens"] = -1

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_invalid_elapsed_seconds_rejected(self):

        self.result["metrics"]["elapsed_seconds"] = (
            "5.5"
        )

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_nonfinite_elapsed_seconds_rejected(self):

        self.result["metrics"]["elapsed_seconds"] = (
            float("inf")
        )

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_invalid_evidence_rejected(self):

        self.result["evidence"] = {}

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_invalid_rag_metrics_rejected(self):

        self.result["metrics"]["rag"] = []

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_invalid_embedding_count_rejected(self):

        self.result["metrics"]["rag"][
            "embedding_requests"
        ] = "1"

        with self.assertRaises(
            EvaluationRunnerError
        ):

            extract_execution_metrics(
                self.result
            )

    def test_valid_metrics_check(self):

        metrics, check = (
            evaluate_execution_metrics(
                self.result
            )
        )

        self.assertIsNotNone(metrics)

        self.assertEqual(
            check.status,
            "passed",
        )

        self.assertEqual(
            check.score,
            1.0,
        )

    def test_invalid_metrics_check(self):

        del self.result["metrics"]

        metrics, check = (
            evaluate_execution_metrics(
                self.result
            )
        )

        self.assertIsNone(metrics)

        self.assertEqual(
            check.status,
            "error",
        )

        self.assertIsNone(check.score)


class TestEvaluationRunner(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):

        self.case = EvaluationCase.model_validate(
            make_case()
        )

        self.result = build_investigation()

        self.runner = EvaluationRunner()

    async def evaluate(self, **kwargs):

        options = {
            "dataset_version": "1.0.0",
            "variant": "mcp_only",
            "mode": "offline",
            "include_semantic": False,
        }

        options.update(kwargs)

        return await self.runner.evaluate(
            self.case,
            self.result,
            **options,
        )

    async def test_offline_evaluation(self):

        run = await self.evaluate()

        self.assertEqual(
            run.evaluation.case_id,
            self.case.id,
        )

        self.assertEqual(
            run.evaluation.mode,
            "offline",
        )

        self.assertIsNone(run.semantic)

    async def test_all_evaluators_combined(self):

        run = await self.evaluate()

        self.assertEqual(
            len(run.evaluation.checks),
            22,
        )

    async def test_unique_check_names(self):

        run = await self.evaluate()

        names = [
            check.name
            for check in run.evaluation.checks
        ]

        self.assertEqual(
            len(names),
            len(set(names)),
        )

    async def test_draft_task_success_unknown(self):

        run = await self.evaluate()

        self.assertEqual(
            run.evaluation.label_status,
            "draft",
        )

        self.assertIsNone(
            run.evaluation.task_success
        )

    async def test_original_result_unchanged(self):

        snapshot = deepcopy(self.result)

        await self.evaluate()

        self.assertEqual(
            self.result,
            snapshot,
        )

    async def test_variant_preserved(self):

        run = await self.evaluate(
            variant="mcp_rag"
        )

        self.assertEqual(
            run.evaluation.variant,
            "mcp_rag",
        )

    async def test_semantic_not_called_when_disabled(self):

        judge = AsyncMock()

        self.runner = EvaluationRunner(
            semantic_judge=judge
        )

        run = await self.evaluate()

        judge.evaluate.assert_not_awaited()

        self.assertIsNone(run.semantic)

    async def test_semantic_failure_preserves_checks(self):

        judge = AsyncMock()

        judge.evaluate.return_value = (
            SemanticJudgeResult(
                status="failed",
                error_code="PROVIDER_UNAVAILABLE",
            )
        )

        self.runner = EvaluationRunner(
            semantic_judge=judge
        )

        run = await self.evaluate(
            include_semantic=True
        )

        self.assertEqual(
            run.semantic.status,
            "failed",
        )

        self.assertEqual(
            len(run.evaluation.checks),
            22,
        )

        self.assertIsNotNone(
            run.evaluation.metrics
        )

        judge.evaluate.assert_awaited_once_with(
            self.case,
            self.result,
        )

    async def test_semantic_timeout_preserved(self):

        judge = AsyncMock()

        judge.evaluate.return_value = (
            SemanticJudgeResult(
                status="timeout",
                error_code="JUDGE_TIMEOUT",
            )
        )

        self.runner = EvaluationRunner(
            semantic_judge=judge
        )

        run = await self.evaluate(
            include_semantic=True
        )

        self.assertEqual(
            run.semantic.status,
            "timeout",
        )

    async def test_missing_metrics_preserves_checks(self):

        del self.result["metrics"]

        run = await self.evaluate()

        self.assertIsNone(
            run.evaluation.metrics
        )

        checks = {
            check.name: check
            for check in run.evaluation.checks
        }

        self.assertEqual(
            checks[
                "execution_metrics_validity"
            ].status,
            "error",
        )

    async def test_missing_agent_status_rejected(self):

        del self.result["status"]

        with self.assertRaises(
            EvaluationRunnerError
        ):

            await self.evaluate()

    async def test_invalid_result_rejected(self):

        self.result = []

        with self.assertRaises(
            EvaluationRunnerError
        ):

            await self.evaluate()

    async def test_duplicate_check_names_rejected(self):

        duplicate = EvaluationCheck(
            name="duplicate_check",
            dimension="evidence",
            status="passed",
            score=1.0,
            reason="Test duplicate check.",
        )

        with patch(
            "agents.evaluation.runner.evaluate_grounding",
            return_value=[
                duplicate,
                duplicate,
            ],
        ):

            with self.assertRaises(
                EvaluationRunnerError
            ):

                await self.evaluate()

    async def test_artifact_preserves_numeric_metrics(self):

        run = await self.evaluate()

        artifact = run.to_artifact()

        self.assertEqual(
            artifact["evaluation"]["metrics"][
                "total_tokens"
            ],
            3500,
        )

        self.assertIsNone(
            artifact["semantic"]
        )

    async def test_artifact_redacts_sensitive_reason(self):

        check = EvaluationCheck(
            name="redaction_test",
            dimension="evidence",
            status="passed",
            score=1.0,
            reason=(
                "password=synthetic-secret-value"
            ),
        )

        with patch(
            "agents.evaluation.runner.evaluate_grounding",
            return_value=[check],
        ):

            run = await self.evaluate()

        artifact = run.to_artifact()

        checks = {
            item["name"]: item
            for item in artifact[
                "evaluation"
            ]["checks"]
        }

        reason = checks[
            "redaction_test"
        ]["reason"]

        self.assertNotIn(
            "synthetic-secret-value",
            reason,
        )

        self.assertIn(
            "[REDACTED]",
            reason,
        )


if __name__ == "__main__":
    unittest.main()
