import asyncio

from pydantic import ValidationError

from agents.costing.judge_cost import (
    estimate_judge_cost,
)

from agents.evaluation.schemas import (
    EvaluationCase,
)

from agents.evaluation.settings import (
    JudgeSettings,
    judge_settings,
)

from agents.evaluation.judge_budget import (
    JudgeBudget,
    JudgeBudgetExceeded,
)

from agents.evaluation.judge_input import (
    prepare_judge_input,
    JudgeInputError,
)

from agents.evaluation.judge_provider import (
    JudgeProvider,
    JudgeProviderError,
)

from agents.evaluation.gemini_judge import (
    GeminiJudgeProvider,
)

from agents.evaluation.judge_validator import (
    parse_judge_response,
    JudgeResponseError,
)

from agents.evaluation.judge_schemas import (
    JudgeExecutionMetrics,
    SemanticJudgeResult,
)


class SemanticJudge:

    def __init__(
        self,
        *,
        settings: JudgeSettings | None = None,
        provider: JudgeProvider | None = None,
    ):

        self.settings = (
            settings
            if settings is not None
            else judge_settings
        )

        self.provider = (
            provider
            if provider is not None
            else GeminiJudgeProvider()
        )

    def build_metrics(
        self,
        budget: JudgeBudget,
    ) -> JudgeExecutionMetrics:

        return JudgeExecutionMetrics(

            provider=self.settings.provider,

            model=self.settings.model,

            requests=budget.requests,

            input_tokens=budget.input_tokens,

            output_tokens=budget.output_tokens,

            thinking_tokens=budget.thinking_tokens,

            total_tokens=budget.total_tokens,

            elapsed_seconds=round(
                budget.elapsed_seconds,
                3,
            ),

            estimated_cost_usd=estimate_judge_cost(budget),

        )

    def failure(
        self,
        status,
        error_code,
        budget,
    ) -> SemanticJudgeResult:

        return SemanticJudgeResult(

            status=status,

            metrics=self.build_metrics(
                budget
            ),

            error_code=error_code,

        )

    async def evaluate(
        self,
        case: EvaluationCase,
        result: dict,
    ) -> SemanticJudgeResult:

        budget = JudgeBudget(
            settings=self.settings
        )

        if not self.settings.enabled:

            return SemanticJudgeResult(
                status="disabled",
                metrics=self.build_metrics(
                    budget
                ),
            )

        try:

            prepared = prepare_judge_input(

                case,

                result,

                settings=self.settings,

            )

            budget.reserve_request(
                prepared.estimated_input_tokens
            )

            async with asyncio.timeout(
                budget.remaining_seconds
            ):

                response = await self.provider.generate(

                    prepared,

                    self.settings,

                )

                budget.record_usage(

                    input_tokens=(
                        response.input_tokens
                    ),

                    output_tokens=(
                        response.output_tokens
                    ),

                    thinking_tokens=(
                        response.thinking_tokens
                    ),

                    total_tokens=(
                        response.total_tokens
                    ),

                )

                if response.finish_reason != "STOP":

                    return self.failure(

                        "validation_failed",

                        "JUDGE_RESPONSE_NOT_COMPLETE",

                        budget,

                    )

                validated = parse_judge_response(

                    response.text,

                    prepared,

                )

                budget.check_duration()

            return SemanticJudgeResult(

                status="completed",

                response=validated,

                metrics=self.build_metrics(
                    budget
                ),

            )

        except TimeoutError:

            return self.failure(

                "timeout",

                "JUDGE_TIMEOUT",

                budget,

            )

        except JudgeBudgetExceeded:

            return self.failure(

                "budget_exhausted",

                "JUDGE_BUDGET_EXHAUSTED",

                budget,

            )

        except JudgeInputError:

            return self.failure(

                "validation_failed",

                "JUDGE_INPUT_INVALID",

                budget,

            )

        except JudgeResponseError as error:

            return self.failure(

                "validation_failed",

                error.code,

                budget,

            )

        except JudgeProviderError as error:

            return self.failure(

                "failed",

                error.code,

                budget,

            )

        except ValidationError:

            return self.failure(

                "validation_failed",

                "JUDGE_SCHEMA_VALIDATION_FAILED",

                budget,

            )

        except ValueError:

            return self.failure(

                "validation_failed",

                "JUDGE_VALUE_INVALID",

                budget,

            )

        except Exception:

            return self.failure(

                "failed",

                "JUDGE_EXECUTION_FAILED",

                budget,

            )
