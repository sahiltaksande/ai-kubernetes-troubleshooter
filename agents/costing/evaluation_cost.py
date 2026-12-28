import math


def extract_estimated_llm_cost(
    metrics: dict,
) -> float | None:

    cost = metrics.get("cost")

    # Historical investigations may not contain
    # monetary cost information.

    if cost is None:
        return None

    if not isinstance(cost, dict):

        raise ValueError(
            "Invalid investigation cost metadata."
        )

    status = cost.get("status")

    value = cost.get("estimated_llm_cost_usd")

    if status not in (
        "estimated",
        "unknown",
        "no_usage",
    ):

        raise ValueError(
            "Invalid investigation cost status."
        )

    if status == "unknown":

        if value is not None:

            raise ValueError(
                "Unknown cost cannot contain an estimate."
            )

        return None

    if cost.get("currency") != "USD":

        raise ValueError(
            "Unsupported cost currency."
        )

    if (
        cost.get("basis")
        != "standard_uncached_list_price"
    ):

        raise ValueError(
            "Unsupported cost estimation basis."
        )

    if (
        type(value) not in (int, float)
        or value < 0
        or not math.isfinite(value)
    ):

        raise ValueError(
            "Invalid estimated LLM cost."
        )

    if status == "no_usage":

        if (
            value != 0
            or metrics.get("llm_requests") != 0
        ):

            raise ValueError(
                "Invalid zero-usage cost."
            )

    if status == "estimated":

        if metrics.get("usage_complete") is not True:

            raise ValueError(
                "Estimated cost requires complete usage."
            )

        requests = metrics.get("llm_requests")

        if type(requests) is not int or requests <= 0:

            raise ValueError(
                "Invalid estimated request count."
            )

        if (
            metrics.get("complete_usage_requests")
            != requests
            or metrics.get("unknown_usage_requests") != 0
        ):

            raise ValueError(
                "Inconsistent usage completeness."
            )

        breakdown = cost.get("breakdown")

        if not isinstance(breakdown, dict):

            raise ValueError(
                "Cost breakdown is missing."
            )

        total = breakdown.get("total_cost_usd")

        if (
            type(total) not in (int, float)
            or total != value
        ):

            raise ValueError(
                "Cost breakdown does not match estimate."
            )

    return float(value)
