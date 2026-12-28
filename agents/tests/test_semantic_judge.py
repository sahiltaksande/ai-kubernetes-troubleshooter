import asyncio
import json
import unittest

from dataclasses import replace
from unittest.mock import patch

from agents.evaluation.schemas import EvaluationCase
from agents.evaluation.settings import JudgeSettings

from agents.evaluation.semantic_judge import (
    SemanticJudge,
)

from agents.evaluation.gemini_judge import (
    GeminiJudgeProvider,
    build_judge_schema,
)

from agents.evaluation.judge_provider import (
    JudgeProviderResponse,
    JudgeProviderError,
)

from agents.tests.test_evaluation_dataset import (
    make_case,
)

from agents.tests.test_deterministic_evaluation import (
    build_result,
)

from agents.tests.test_judge_validator import (
    build_judge_response,
)


class MockJudgeProvider:

    def __init__(
        self,
        *,
        overrides=None,
        error=None,
    ):

        self.calls = 0
        self.overrides = overrides or {}
        self.error = error

    async def generate(
        self,
        prepared,
        settings,
    ):

        self.calls += 1

        if self.error is not None:

            raise self.error

        values = {
            "text": json.dumps(
                build_judge_response(prepared)
            ),
            "finish_reason": "STOP",
            "input_tokens": 3000,
            "output_tokens": 700,
            "thinking_tokens": 0,
            "total_tokens": 3700,
        }

        values.update(self.overrides)

        return JudgeProviderResponse(**values)


class TestSemanticJudge(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):

        self.case = EvaluationCase.model_validate(
            make_case()
        )

        self.result = build_result()

        with patch.dict("os.environ", {}, clear=True):

            self.settings = JudgeSettings(
                enabled=True
            )

        self.provider = MockJudgeProvider()

    async def evaluate(
        self,
        *,
        provider=None,
        settings=None,
    ):

        judge = SemanticJudge(

            settings=(
                settings
                if settings is not None
                else self.settings
            ),

            provider=(
                provider
                if provider is not None
                else self.provider
            ),

        )

        return await judge.evaluate(
            self.case,
            self.result,
        )

    async def test_successful_evaluation(self):

        result = await self.evaluate()

        self.assertEqual(
            result.status,
            "completed",
        )

        self.assertIsNotNone(result.response)

        self.assertEqual(
            len(result.response.dimension_assessments),
            7,
        )

    async def test_disabled_judge(self):

        result = await self.evaluate(
            settings=replace(
                self.settings,
                enabled=False,
            )
        )

        self.assertEqual(result.status, "disabled")

        self.assertEqual(self.provider.calls, 0)

        self.assertEqual(result.metrics.requests, 0)

    async def test_disabled_judge_ignores_invalid_input(self):

        self.result["report"] = None

        result = await self.evaluate(
            settings=replace(
                self.settings,
                enabled=False,
            )
        )

        self.assertEqual(result.status, "disabled")

        self.assertEqual(self.provider.calls, 0)

    async def test_single_provider_request(self):

        result = await self.evaluate()

        self.assertEqual(self.provider.calls, 1)

        self.assertEqual(result.metrics.requests, 1)

    async def test_usage_accounting(self):

        result = await self.evaluate()

        self.assertEqual(
            result.metrics.input_tokens,
            3000,
        )

        self.assertEqual(
            result.metrics.output_tokens,
            700,
        )

        self.assertEqual(
            result.metrics.total_tokens,
            3700,
        )

    async def test_thinking_token_accounting(self):

        provider = MockJudgeProvider(
            overrides={
                "thinking_tokens": 200,
                "total_tokens": 3900,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.status,
            "completed",
        )

        self.assertEqual(
            result.metrics.thinking_tokens,
            200,
        )

        self.assertEqual(
            result.metrics.total_tokens,
            3900,
        )

    async def test_complete_usage_cost(self):

        result = await self.evaluate()

        self.assertEqual(
            result.metrics.estimated_cost_usd,
            0.00265,
        )

    async def test_cost_with_thinking_tokens(self):

        provider = MockJudgeProvider(
            overrides={
                "thinking_tokens": 200,
                "total_tokens": 3900,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.metrics.estimated_cost_usd,
            0.00315,
        )

    async def test_cost_missing_thinking_reconciled(self):

        provider = MockJudgeProvider(
            overrides={
                "thinking_tokens": None,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.metrics.estimated_cost_usd,
            0.00265,
        )

    async def test_cost_missing_thinking_unreconciled(self):

        provider = MockJudgeProvider(
            overrides={
                "thinking_tokens": None,
                "total_tokens": 3900,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertIsNone(
            result.metrics.estimated_cost_usd
        )

    async def test_cost_missing_input_tokens(self):

        provider = MockJudgeProvider(
            overrides={
                "input_tokens": None,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertIsNone(
            result.metrics.estimated_cost_usd
        )

    async def test_cost_provider_failure(self):

        provider = MockJudgeProvider(
            error=JudgeProviderError(
                "PROVIDER_UNAVAILABLE"
            )
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.metrics.requests,
            1,
        )

        self.assertIsNone(
            result.metrics.estimated_cost_usd
        )

    async def test_cost_invalid_response(self):

        provider = MockJudgeProvider(
            overrides={
                "text": "invalid JSON",
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.status,
            "validation_failed",
        )

        self.assertEqual(
            result.metrics.estimated_cost_usd,
            0.00265,
        )

    async def test_cost_rejected_input(self):

        self.result["report"] = None

        result = await self.evaluate()

        self.assertEqual(
            result.metrics.requests,
            0,
        )

        self.assertEqual(
            result.metrics.estimated_cost_usd,
            0.0,
        )

    async def test_missing_report(self):

        self.result["report"] = None

        result = await self.evaluate()

        self.assertEqual(
            result.status,
            "validation_failed",
        )

        self.assertEqual(self.provider.calls, 0)

    async def test_invalid_evidence(self):

        self.result["evidence"] = [
            {"id": "E1"}
        ]

        result = await self.evaluate()

        self.assertEqual(
            result.status,
            "validation_failed",
        )

        self.assertEqual(
            result.error_code,
            "JUDGE_INPUT_INVALID",
        )

        self.assertEqual(self.provider.calls, 0)

    async def test_preflight_budget_exhausted(self):

        settings = replace(
            self.settings,
            max_input_tokens=1000,
        )

        result = await self.evaluate(
            settings=settings
        )

        self.assertEqual(
            result.status,
            "budget_exhausted",
        )

        self.assertEqual(self.provider.calls, 0)

        self.assertEqual(result.metrics.requests, 0)

    async def test_actual_total_budget_exhausted(self):

        provider = MockJudgeProvider(
            overrides={
                "total_tokens": 32001
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.status,
            "budget_exhausted",
        )

        self.assertEqual(
            result.metrics.total_tokens,
            32001,
        )

        self.assertIsNone(result.response)

    async def test_actual_input_budget_exhausted(self):

        provider = MockJudgeProvider(
            overrides={
                "input_tokens": 24001,
                "total_tokens": 24701,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.status,
            "budget_exhausted",
        )

    async def test_actual_output_budget_exhausted(self):

        provider = MockJudgeProvider(
            overrides={
                "output_tokens": 4097,
                "total_tokens": 7097,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.status,
            "budget_exhausted",
        )

    async def test_missing_usage_metadata(self):

        provider = MockJudgeProvider(
            overrides={
                "input_tokens": None,
                "output_tokens": None,
                "thinking_tokens": None,
                "total_tokens": None,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.status,
            "validation_failed",
        )

        self.assertIsNone(result.response)

    async def test_negative_token_usage(self):

        provider = MockJudgeProvider(
            overrides={
                "input_tokens": -1,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.status,
            "validation_failed",
        )

    async def test_incomplete_response(self):

        provider = MockJudgeProvider(
            overrides={
                "finish_reason": "MAX_TOKENS",
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.status,
            "validation_failed",
        )

        self.assertEqual(
            result.error_code,
            "JUDGE_RESPONSE_NOT_COMPLETE",
        )

        self.assertEqual(
            result.metrics.total_tokens,
            3700,
        )

    async def test_missing_finish_reason(self):

        provider = MockJudgeProvider(
            overrides={
                "finish_reason": None,
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.error_code,
            "JUDGE_RESPONSE_NOT_COMPLETE",
        )

    async def test_empty_response(self):

        provider = MockJudgeProvider(
            overrides={"text": ""}
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.error_code,
            "EMPTY_JUDGE_RESPONSE",
        )

    async def test_malformed_json(self):

        provider = MockJudgeProvider(
            overrides={
                "text": '{"invalid":'
            }
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.error_code,
            "INVALID_JUDGE_JSON",
        )

    async def test_invalid_response_schema(self):

        provider = MockJudgeProvider(
            overrides={"text": "{}"}
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.error_code,
            "INVALID_JUDGE_SCHEMA",
        )

    async def test_rate_limit_error(self):

        provider = MockJudgeProvider(
            error=JudgeProviderError(
                "RATE_LIMITED"
            )
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(result.status, "failed")

        self.assertEqual(
            result.error_code,
            "RATE_LIMITED",
        )

        self.assertEqual(provider.calls, 1)

    async def test_access_denied(self):

        provider = MockJudgeProvider(
            error=JudgeProviderError(
                "PROVIDER_ACCESS_DENIED"
            )
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(result.status, "failed")

        self.assertEqual(
            result.error_code,
            "PROVIDER_ACCESS_DENIED",
        )

    async def test_provider_timeout(self):

        provider = MockJudgeProvider(
            error=TimeoutError()
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(result.status, "timeout")

        self.assertEqual(
            result.error_code,
            "JUDGE_TIMEOUT",
        )

    async def test_async_deadline_enforced(self):

        class SlowProvider:

            async def generate(
                self,
                prepared,
                settings,
            ):

                await asyncio.sleep(1)

        with patch(
            "agents.evaluation.semantic_judge."
            "JudgeBudget.remaining_seconds",
            new_callable=lambda: property(
                lambda self: 0.01
            ),
        ):

            result = await self.evaluate(
                provider=SlowProvider()
            )

        self.assertEqual(
            result.status,
            "timeout",
        )

    async def test_unexpected_error_sanitized(self):

        provider = MockJudgeProvider(
            error=RuntimeError(
                "synthetic-sensitive-value"
            )
        )

        result = await self.evaluate(
            provider=provider
        )

        self.assertEqual(
            result.error_code,
            "JUDGE_EXECUTION_FAILED",
        )

        self.assertNotIn(
            "synthetic-sensitive-value",
            result.model_dump_json(),
        )

    async def test_external_cancellation_propagates(self):

        provider = MockJudgeProvider(
            error=asyncio.CancelledError()
        )

        with self.assertRaises(
            asyncio.CancelledError
        ):

            await self.evaluate(
                provider=provider
            )

    async def test_independent_evaluation_budgets(self):

        first = await self.evaluate()

        second = await self.evaluate()

        self.assertEqual(first.status, "completed")

        self.assertEqual(second.status, "completed")

        self.assertEqual(first.metrics.requests, 1)

        self.assertEqual(second.metrics.requests, 1)

        self.assertEqual(self.provider.calls, 2)


class TestGeminiJudgeConfiguration(unittest.TestCase):

    def setUp(self):

        with patch.dict("os.environ", {}, clear=True):

            self.settings = JudgeSettings()

    def test_structured_json_configuration(self):

        config = GeminiJudgeProvider.build_config(
            self.settings
        )

        self.assertEqual(
            config.response_mime_type,
            "application/json",
        )

        self.assertIsNotNone(
            config.response_json_schema
        )

    def test_no_tools_and_function_calling_disabled(self):

        config = GeminiJudgeProvider.build_config(
            self.settings
        )

        self.assertFalse(config.tools)

        self.assertTrue(
            config.automatic_function_calling.disable
        )

    def test_output_token_limit(self):

        config = GeminiJudgeProvider.build_config(
            self.settings
        )

        self.assertEqual(
            config.max_output_tokens,
            self.settings.max_output_tokens,
        )

    def test_score_required_in_provider_schema(self):

        schema = build_judge_schema()

        dimension = schema["$defs"][
            "DimensionAssessment"
        ]

        self.assertIn(
            "score",
            dimension["required"],
        )

    def test_single_candidate(self):

        config = GeminiJudgeProvider.build_config(
            self.settings
        )

        self.assertEqual(
            config.candidate_count,
            1,
        )


class TestGeminiJudgeProvider(
    unittest.IsolatedAsyncioTestCase
):

    async def test_missing_api_key(self):

        from agents.evaluation.judge_input import (
            prepare_judge_input,
        )

        case = EvaluationCase.model_validate(
            make_case()
        )

        prepared = prepare_judge_input(
            case,
            build_result(),
        )

        with patch.dict("os.environ", {}, clear=True):

            settings = JudgeSettings()

            provider = GeminiJudgeProvider()

            with self.assertRaises(
                JudgeProviderError
            ) as context:

                await provider.generate(
                    prepared,
                    settings,
                )

        self.assertEqual(
            context.exception.code,
            "JUDGE_API_KEY_MISSING",
        )


if __name__ == "__main__":
    unittest.main()
