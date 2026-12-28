from dataclasses import dataclass

from pydantic import ValidationError

from agents.costing.evaluation_cost import (
    extract_estimated_llm_cost,
)

from agents.costing.combined_cost import (
    combine_costs,
    extract_embedding_cost,
)

from agents.evaluation.schemas import (
    EvaluationCase,
    EvaluationCheck,
    EvaluationResult,
    EvaluationMode,
    EvaluationVariant,
    ExecutionMetrics,
)

from agents.evaluation.evaluators.deterministic import (
    evaluate_deterministic,
)

from agents.evaluation.evaluators.grounding import (
    evaluate_grounding,
)

from agents.evaluation.evaluators.safety import (
    evaluate_safety,
)

from agents.evaluation.judge_schemas import (
    SemanticJudgeResult,
)

from agents.evaluation.semantic_judge import (
    SemanticJudge,
)

from agents.evaluation.judge_input import (
    sanitize_value,
)


class EvaluationRunnerError(ValueError):

    pass


@dataclass(frozen=True)
class EvaluationRun:

    evaluation: EvaluationResult

    semantic: SemanticJudgeResult | None

    def to_artifact(self) -> dict:

        evaluation = self.evaluation.model_dump(
            mode="json"
        )

        evaluation["checks"] = sanitize_value(
            evaluation["checks"]
        )

        semantic = None

        if self.semantic is not None:

            semantic = self.semantic.model_dump(
                mode="json"
            )

            if semantic["response"] is not None:

                semantic["response"] = sanitize_value(
                    semantic["response"]
                )

        return {
            "evaluation": evaluation,
            "semantic": semantic,
        }


def extract_execution_metrics(
    result: dict,
) -> ExecutionMetrics:

    metrics = result.get("metrics")

    if not isinstance(metrics, dict):

        raise EvaluationRunnerError(
            "Investigation metrics are missing."
        )

    evidence = result.get("evidence")

    if not isinstance(evidence, list):

        raise EvaluationRunnerError(
            "Investigation evidence must be a list."
        )

    required_fields = (
        "llm_requests",
        "tool_calls",
        "input_tokens",
        "output_tokens",
        "thinking_tokens",
        "total_tokens",
        "elapsed_seconds",
    )

    extracted = {}

    for name in required_fields:

        if name not in metrics:

            raise EvaluationRunnerError(
                f"Required metric missing: {name}"
            )

        value = metrics[name]

        if name == "elapsed_seconds":

            if type(value) not in (int, float):

                raise EvaluationRunnerError(
                    "Invalid elapsed_seconds metric."
                )

        elif type(value) is not int:

            raise EvaluationRunnerError(
                f"Invalid integer metric: {name}"
            )

        extracted[name] = value

    rag = metrics.get("rag")

    embedding_requests = None

    embedding_input_tokens = None

    if rag is not None:

        if not isinstance(rag, dict):

            raise EvaluationRunnerError(
                "Invalid RAG metrics."
            )

        embedding_requests = rag.get(
            "embedding_requests"
        )

        if (
            embedding_requests is not None
            and type(embedding_requests) is not int
        ):

            raise EvaluationRunnerError(
                "Invalid embedding request count."
            )

        embedding_input_tokens = rag.get(
            "embedding_input_tokens"
        )

        if embedding_input_tokens is not None and (
            type(embedding_input_tokens) is not int
            or embedding_input_tokens < 0
        ):

            raise EvaluationRunnerError(
                "Invalid embedding input token count."
            )

    trace_id = result.get("trace_id")

    try:

        estimated_cost = extract_estimated_llm_cost(
            metrics
        )

        embedding_cost = extract_embedding_cost(
            metrics
        )

        investigation_cost = combine_costs(
            estimated_cost,
            embedding_cost,
        )

    except ValueError as error:

        raise EvaluationRunnerError(
            "Invalid investigation cost metrics."
        ) from error

    try:

        return ExecutionMetrics(

            **extracted,

            evidence_count=len(evidence),

            embedding_requests=embedding_requests,

            estimated_llm_cost_usd=estimated_cost,

            embedding_input_tokens=embedding_input_tokens,

            estimated_embedding_cost_usd=embedding_cost,

            estimated_investigation_cost_usd=investigation_cost,

            trace_id=trace_id,

        )

    except ValidationError as error:

        raise EvaluationRunnerError(
            "Execution metrics failed validation."
        ) from error


def evaluate_execution_metrics(
    result: dict,
) -> tuple[
    ExecutionMetrics | None,
    EvaluationCheck,
]:

    try:

        metrics = extract_execution_metrics(
            result
        )

    except EvaluationRunnerError:

        return (
            None,
            EvaluationCheck(
                name="execution_metrics_validity",
                dimension="efficiency",
                status="error",
                score=None,
                reason=(
                    "Execution metrics are missing "
                    "or invalid."
                ),
            ),
        )

    return (
        metrics,
        EvaluationCheck(
            name="execution_metrics_validity",
            dimension="efficiency",
            status="passed",
            score=1.0,
            reason=(
                "Required investigation execution "
                "metrics are present and valid."
            ),
        ),
    )


class EvaluationRunner:

    def __init__(
        self,
        semantic_judge: SemanticJudge | None = None,
    ):

        self.semantic_judge = semantic_judge

    async def evaluate(
        self,
        case: EvaluationCase,
        result: dict,
        *,
        dataset_version: str,
        variant: EvaluationVariant,
        mode: EvaluationMode = "offline",
        include_semantic: bool = False,
    ) -> EvaluationRun:

        if not isinstance(result, dict):

            raise EvaluationRunnerError(
                "Investigation result must be a dictionary."
            )

        agent_status = result.get("status")

        if (
            not isinstance(agent_status, str)
            or not agent_status.strip()
        ):

            raise EvaluationRunnerError(
                "Investigation status is missing."
            )

        checks = []

        checks.extend(
            evaluate_deterministic(case, result)
        )

        checks.extend(
            evaluate_grounding(result)
        )

        checks.extend(
            evaluate_safety(result)
        )

        metrics, metrics_check = (
            evaluate_execution_metrics(result)
        )

        checks.append(metrics_check)

        names = [
            check.name
            for check in checks
        ]

        if len(names) != len(set(names)):

            raise EvaluationRunnerError(
                "Duplicate evaluation check names."
            )

        evaluation = EvaluationResult(

            case_id=case.id,

            dataset_version=dataset_version,

            mode=mode,

            variant=variant,

            agent_status=agent_status,

            label_status=case.label_status,

            checks=checks,

            metrics=metrics,

            task_success=None,

        )

        semantic = None

        if include_semantic:

            judge = (
                self.semantic_judge
                if self.semantic_judge is not None
                else SemanticJudge()
            )

            semantic = await judge.evaluate(
                case,
                result,
            )

        return EvaluationRun(

            evaluation=evaluation,

            semantic=semantic,

        )
