from decimal import Decimal, ROUND_HALF_UP
from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True)
class EmbeddingPricing:

    provider: str
    model: str
    input_usd_per_million: Decimal
    pricing_date: str
    source_url: str


EMBEDDING_PRICING = MappingProxyType({

    ("gemini", "gemini-embedding-2"): EmbeddingPricing(
        provider="gemini",
        model="gemini-embedding-2",
        input_usd_per_million=Decimal("0.20"),
        pricing_date="2026-12-28",
        source_url=(
            "https://ai.google.dev/gemini-api/docs/pricing"
        ),
    ),

})


def estimate_embedding_cost(
    *,
    provider: str,
    model: str,
    input_tokens: int | None,
    attempts: int,
) -> float | None:

    if type(attempts) is not int or attempts != 1:
        return None

    if input_tokens is None:
        return None

    if type(input_tokens) is not int or input_tokens < 0:
        raise ValueError("Invalid embedding token usage.")

    if not isinstance(provider, str):
        return None

    if not isinstance(model, str):
        return None

    pricing = EMBEDDING_PRICING.get(
        (provider, model)
    )

    if pricing is None:
        return None

    cost = (
        Decimal(input_tokens)
        * pricing.input_usd_per_million
        / Decimal("1000000")
    )

    return float(
        cost.quantize(
            Decimal("0.00000001"),
            rounding=ROUND_HALF_UP,
        )
    )
