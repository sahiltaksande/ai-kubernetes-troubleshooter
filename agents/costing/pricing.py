from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType


@dataclass(frozen=True)
class ModelPricing:

    provider: str
    model: str

    input_usd_per_million: Decimal
    output_usd_per_million: Decimal
    thinking_usd_per_million: Decimal

    pricing_date: str
    source_url: str

    def __post_init__(self):

        if not self.provider.strip():
            raise ValueError("Provider is required.")

        if not self.model.strip():
            raise ValueError("Model is required.")

        rates = (
            self.input_usd_per_million,
            self.output_usd_per_million,
            self.thinking_usd_per_million,
        )

        for rate in rates:

            if not isinstance(rate, Decimal):
                raise TypeError(
                    "Pricing rates must be Decimal."
                )

            if not rate.is_finite() or rate < 0:
                raise ValueError(
                    "Pricing rates must be finite "
                    "and nonnegative."
                )


PRICING_REGISTRY = MappingProxyType({

    ("gemini", "gemini-3.5-flash-lite"): ModelPricing(

        provider="gemini",
        model="gemini-3.5-flash-lite",

        input_usd_per_million=Decimal("0.30"),
        output_usd_per_million=Decimal("2.50"),
        thinking_usd_per_million=Decimal("2.50"),

        pricing_date="2026-12-28",

        source_url=(
            "https://ai.google.dev/gemini-api/docs/pricing"
        ),
    ),

})


def get_model_pricing(
    provider: str,
    model: str,
) -> ModelPricing | None:

    if not isinstance(provider, str):
        return None

    if not isinstance(model, str):
        return None

    return PRICING_REGISTRY.get(
        (provider, model)
    )
