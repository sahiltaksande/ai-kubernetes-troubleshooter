from decimal import Decimal, ROUND_HALF_UP

from agents.costing.combined_cost import (
    validate_cost,
)


def compare_cost(
    baseline,
    candidate,
) -> dict:

    baseline = validate_cost(baseline)

    candidate = validate_cost(candidate)

    result = {
        "baseline": baseline,
        "candidate": candidate,
        "absolute_change": None,
        "relative_change_percent": None,
        "savings_usd": None,
        "savings_percent": None,
        "comparable": False,
    }

    if baseline is None or candidate is None:

        return result

    baseline_decimal = Decimal(str(baseline))

    candidate_decimal = Decimal(str(candidate))

    difference = (
        candidate_decimal - baseline_decimal
    )

    result["absolute_change"] = float(
        difference.quantize(
            Decimal("0.00000001"),
            rounding=ROUND_HALF_UP,
        )
    )

    result["savings_usd"] = float(
        (-difference).quantize(
            Decimal("0.00000001"),
            rounding=ROUND_HALF_UP,
        )
    )

    result["comparable"] = True

    if baseline_decimal != 0:

        relative_change = (
            difference / baseline_decimal * 100
        )

        result["relative_change_percent"] = float(
            relative_change.quantize(
                Decimal("0.000001"),
                rounding=ROUND_HALF_UP,
            )
        )

        result["savings_percent"] = float(
            (-relative_change).quantize(
                Decimal("0.000001"),
                rounding=ROUND_HALF_UP,
            )
        )

    return result


def compare_evaluation_costs(
    baseline: dict,
    candidate: dict,
) -> dict:

    fields = (
        "llm_cost_usd",
        "embedding_cost_usd",
        "investigation_cost_usd",
        "judge_cost_usd",
        "evaluated_run_cost_usd",
    )

    if baseline["currency"] != candidate["currency"]:

        raise ValueError(
            "Cost comparison currency mismatch."
        )

    if (
        baseline["investigations"]
        != candidate["investigations"]
    ):

        raise ValueError(
            "Cost comparison investigation count mismatch."
        )

    comparisons = {}

    for field in fields:

        baseline_summary = baseline[field]

        candidate_summary = candidate[field]

        comparisons[field] = compare_cost(

            baseline_summary["total"]
            if baseline_summary["complete"]
            else None,

            candidate_summary["total"]
            if candidate_summary["complete"]
            else None,
        )

    return comparisons
