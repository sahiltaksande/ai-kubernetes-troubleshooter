import math

from decimal import Decimal, ROUND_HALF_UP


def validate_cost(value) -> float | None:

    if value is None:
        return None

    if (
        type(value) not in (int, float)
        or value < 0
    ):

        raise ValueError("Invalid cost value.")

    try:

        normalized = float(value)

    except OverflowError as error:

        raise ValueError(
            "Invalid cost value."
        ) from error

    if not math.isfinite(normalized):

        raise ValueError("Invalid cost value.")

    return normalized


def combine_costs(*values) -> float | None:

    normalized = [
        validate_cost(value)
        for value in values
    ]

    if any(value is None for value in normalized):

        return None

    total = sum(
        (Decimal(str(value)) for value in normalized),
        Decimal("0"),
    )

    return float(
        total.quantize(
            Decimal("0.00000001"),
            rounding=ROUND_HALF_UP,
        )
    )


def extract_embedding_cost(
    metrics: dict,
) -> float | None:

    rag = metrics.get("rag")

    if rag is None:
        return None

    if not isinstance(rag, dict):

        raise ValueError("Invalid RAG metrics.")

    status = rag.get("status")

    cost = validate_cost(
        rag.get("estimated_embedding_cost_usd")
    )

    requests = rag.get("embedding_requests")

    attempts = rag.get("embedding_api_attempts")

    tokens = rag.get("embedding_input_tokens")

    if status == "disabled":

        if (
            type(requests) is not int
            or requests != 0
        ):

            raise ValueError(
                "Invalid disabled RAG request count."
            )

        if cost is not None and cost != 0:

            raise ValueError(
                "Disabled RAG cannot have embedding cost."
            )

        if attempts is not None and (
            type(attempts) is not int
            or attempts != 0
        ):

            raise ValueError(
                "Disabled RAG cannot have API attempts."
            )

        if tokens is not None and (
            type(tokens) is not int
            or tokens != 0
        ):

            raise ValueError(
                "Disabled RAG cannot have token usage."
            )

        return 0.0

    if cost is None:

        return None

    if status not in (
        "completed",
        "partial",
        "no_results",
    ):

        raise ValueError(
            "Unexpected retrieval cost status."
        )

    if type(requests) is not int or requests != 1:

        raise ValueError(
            "Invalid embedding request count."
        )

    if type(attempts) is not int or attempts != 1:

        raise ValueError(
            "Embedding cost requires complete attempt usage."
        )

    if type(tokens) is not int or tokens < 0:

        raise ValueError(
            "Embedding cost requires valid token usage."
        )

    return cost


def summarize_costs(values) -> dict:

    values = [
        validate_cost(value)
        for value in values
    ]

    known = [
        value
        for value in values
        if value is not None
    ]

    complete = len(known) == len(values)

    subtotal = (
        combine_costs(*known)
        if known
        else None
    )

    return {
        "known_total": subtotal,

        "known_count": len(known),

        "unknown_count": (
            len(values) - len(known)
        ),

        "complete": complete,

        "total": (
            subtotal
            if complete
            else None
        ),
    }
