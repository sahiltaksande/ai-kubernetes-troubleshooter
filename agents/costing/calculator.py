from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from agents.costing.pricing import (
    ModelPricing,
    get_model_pricing,
)

MILLION = Decimal("1000000")

COST_PRECISION = Decimal("0.00000001")

@dataclass(frozen=True)
class CostEstimate:

    provider: str
    model: str

    input_cost_usd: Decimal
    output_cost_usd: Decimal
    thinking_cost_usd: Decimal
    total_cost_usd: Decimal

    pricing_date: str
    pricing_source: str

    basis: str = "standard_uncached_list_price"

    def to_dict(self) -> dict:

        return {
            "provider": self.provider,
            "model": self.model,

            "input_cost_usd": float(
                self.input_cost_usd
            ),

            "output_cost_usd": float(
                self.output_cost_usd
            ),

            "thinking_cost_usd": float(
                self.thinking_cost_usd
            ),

            "total_cost_usd": float(
                self.total_cost_usd
            ),

            "pricing_date": self.pricing_date,
            "pricing_source": self.pricing_source,
            "basis": self.basis,
        }

def round_cost(value: Decimal) -> Decimal:

    return value.quantize(
        COST_PRECISION,
        rounding=ROUND_HALF_UP,
    )

def estimate_llm_cost(
    *,
    provider: str,
    model: str,
    input_tokens: int | None,
    output_tokens: int | None,
    thinking_tokens: int | None,
    total_tokens: int | None,
    pricing: ModelPricing | None = None,
) -> CostEstimate | None:

    usage = (
        input_tokens,
        output_tokens,
        thinking_tokens,
        total_tokens,
    )

    if any(value is None for value in usage):
        return None

    for value in usage:

        if type(value) is not int:
            raise ValueError(
                "Token counts must be integers."
            )

        if value < 0:
            raise ValueError(
                "Token counts cannot be negative."
            )

    if (
        input_tokens
        + output_tokens
        + thinking_tokens
        != total_tokens
    ):

        return None

    if pricing is None:

        pricing = get_model_pricing(
            provider,
            model,
        )

    if pricing is None:
        return None

    if (
        pricing.provider != provider
        or pricing.model != model
    ):

        raise ValueError(
            "Pricing does not match provider and model."
        )

    input_cost = (
        Decimal(input_tokens)
        * pricing.input_usd_per_million
        / MILLION
    )

    output_cost = (
        Decimal(output_tokens)
        * pricing.output_usd_per_million
        / MILLION
    )

    thinking_cost = (
        Decimal(thinking_tokens)
        * pricing.thinking_usd_per_million
        / MILLION
    )

    total_cost = (
        input_cost
        + output_cost
        + thinking_cost
    )

    return CostEstimate(

        provider=provider,
        model=model,

        input_cost_usd=round_cost(input_cost),

        output_cost_usd=round_cost(output_cost),

        thinking_cost_usd=round_cost(thinking_cost),

        total_cost_usd=round_cost(total_cost),

        pricing_date=pricing.pricing_date,

        pricing_source=pricing.source_url,
    )
