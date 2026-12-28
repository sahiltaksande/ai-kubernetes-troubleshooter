from agents.budget import InvestigationBudget

from agents.costing.calculator import (
    estimate_llm_cost,
)


def summarize_investigation_cost(
    budget: InvestigationBudget,
    *,
    provider: str,
    model: str,
) -> dict:

    summary = {
        "status": "unknown",
        "estimated_llm_cost_usd": None,
        "basis": "standard_uncached_list_price",
        "currency": "USD",
        "reason": None,
        "breakdown": None,
    }

    if not budget.usage_complete:

        summary["reason"] = "INCOMPLETE_TOKEN_USAGE"

        return summary

    if budget.llm_requests == 0:

        summary["status"] = "no_usage"
        summary["estimated_llm_cost_usd"] = 0.0

        return summary

    estimate = estimate_llm_cost(
        provider=provider,
        model=model,
        input_tokens=budget.input_tokens,
        output_tokens=budget.output_tokens,
        thinking_tokens=budget.thinking_tokens,
        total_tokens=budget.total_tokens,
    )

    if estimate is None:

        summary["reason"] = (
            "PRICING_OR_USAGE_UNAVAILABLE"
        )

        return summary

    summary["status"] = "estimated"

    summary["estimated_llm_cost_usd"] = float(
        estimate.total_cost_usd
    )

    summary["breakdown"] = estimate.to_dict()

    return summary
