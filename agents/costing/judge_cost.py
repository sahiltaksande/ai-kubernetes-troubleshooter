from agents.evaluation.judge_budget import (
    JudgeBudget,
)

from agents.costing.calculator import (
    estimate_llm_cost,
)


def estimate_judge_cost(
    budget: JudgeBudget,
) -> float | None:

    if budget.requests == 0:

        return 0.0

    if budget.requests != 1:

        return None

    if not budget.usage_recorded:

        return None

    input_tokens = budget.input_tokens
    output_tokens = budget.output_tokens
    thinking_tokens = budget.thinking_tokens
    total_tokens = budget.total_tokens

    required = (
        input_tokens,
        output_tokens,
        total_tokens,
    )

    if any(
        type(value) is not int or value < 0
        for value in required
    ):

        return None

    if thinking_tokens is None:

        if input_tokens + output_tokens != total_tokens:

            return None

        thinking_tokens = 0

    if (
        type(thinking_tokens) is not int
        or thinking_tokens < 0
    ):

        return None

    estimate = estimate_llm_cost(
        provider=budget.settings.provider,
        model=budget.settings.model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        thinking_tokens=thinking_tokens,
        total_tokens=total_tokens,
    )

    if estimate is None:

        return None

    return float(estimate.total_cost_usd)
