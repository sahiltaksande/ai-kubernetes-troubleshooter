import unittest

from dataclasses import FrozenInstanceError, replace
from decimal import Decimal

from agents.costing.pricing import (
    ModelPricing,
    PRICING_REGISTRY,
    get_model_pricing,
)

from agents.costing.calculator import (
    estimate_llm_cost,
    round_cost,
)


PROVIDER = "gemini"
MODEL = "gemini-3.5-flash-lite"


def make_estimate(**overrides):

    arguments = {
        "provider": PROVIDER,
        "model": MODEL,
        "input_tokens": 10000,
        "output_tokens": 1000,
        "thinking_tokens": 500,
        "total_tokens": 11500,
    }

    arguments.update(overrides)

    return estimate_llm_cost(**arguments)


class TestModelPricing(unittest.TestCase):

    def setUp(self):

        self.pricing = get_model_pricing(
            PROVIDER,
            MODEL,
        )

    def test_known_model(self):

        self.assertIsInstance(
            self.pricing,
            ModelPricing,
        )

    def test_input_rate(self):

        self.assertEqual(
            self.pricing.input_usd_per_million,
            Decimal("0.30"),
        )

    def test_output_rate(self):

        self.assertEqual(
            self.pricing.output_usd_per_million,
            Decimal("2.50"),
        )

    def test_thinking_rate(self):

        self.assertEqual(
            self.pricing.thinking_usd_per_million,
            Decimal("2.50"),
        )

    def test_unknown_model(self):

        self.assertIsNone(
            get_model_pricing(
                PROVIDER,
                "unknown-model",
            )
        )

    def test_unknown_provider(self):

        self.assertIsNone(
            get_model_pricing(
                "unknown-provider",
                MODEL,
            )
        )

    def test_invalid_lookup_types(self):

        self.assertIsNone(
            get_model_pricing(None, MODEL)
        )

        self.assertIsNone(
            get_model_pricing(PROVIDER, [])
        )

    def test_registry_is_immutable(self):

        with self.assertRaises(TypeError):

            PRICING_REGISTRY[
                ("mock", "test")
            ] = self.pricing

    def test_pricing_is_immutable(self):

        with self.assertRaises(FrozenInstanceError):

            self.pricing.input_usd_per_million = (
                Decimal("100")
            )

    def test_negative_rate_rejected(self):

        with self.assertRaises(ValueError):

            replace(
                self.pricing,
                input_usd_per_million=Decimal("-1"),
            )

    def test_nonfinite_rates_rejected(self):

        for value in (
            Decimal("NaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    replace(
                        self.pricing,
                        output_usd_per_million=value,
                    )

    def test_float_rate_rejected(self):

        with self.assertRaises(TypeError):

            replace(
                self.pricing,
                input_usd_per_million=0.30,
            )

    def test_empty_provider_rejected(self):

        with self.assertRaises(ValueError):

            replace(
                self.pricing,
                provider=" ",
            )

    def test_empty_model_rejected(self):

        with self.assertRaises(ValueError):

            replace(
                self.pricing,
                model="",
            )


class TestCostCalculator(unittest.TestCase):

    def test_input_cost(self):

        self.assertEqual(
            make_estimate().input_cost_usd,
            Decimal("0.003"),
        )

    def test_output_cost(self):

        self.assertEqual(
            make_estimate().output_cost_usd,
            Decimal("0.0025"),
        )

    def test_thinking_cost(self):

        self.assertEqual(
            make_estimate().thinking_cost_usd,
            Decimal("0.00125"),
        )

    def test_total_cost(self):

        self.assertEqual(
            make_estimate().total_cost_usd,
            Decimal("0.00675"),
        )

    def test_zero_usage(self):

        result = make_estimate(
            input_tokens=0,
            output_tokens=0,
            thinking_tokens=0,
            total_tokens=0,
        )

        self.assertEqual(
            result.total_cost_usd,
            Decimal("0"),
        )

    def test_no_thinking_tokens(self):

        result = make_estimate(
            thinking_tokens=0,
            total_tokens=11000,
        )

        self.assertEqual(
            result.total_cost_usd,
            Decimal("0.0055"),
        )

    def test_unknown_model(self):

        self.assertIsNone(
            make_estimate(model="unknown")
        )

    def test_unknown_provider(self):

        self.assertIsNone(
            make_estimate(provider="unknown")
        )

    def test_missing_usage(self):

        for field in (
            "input_tokens",
            "output_tokens",
            "thinking_tokens",
            "total_tokens",
        ):

            with self.subTest(field=field):

                self.assertIsNone(
                    make_estimate(**{field: None})
                )

    def test_negative_usage(self):

        for field in (
            "input_tokens",
            "output_tokens",
            "thinking_tokens",
            "total_tokens",
        ):

            with self.subTest(field=field):

                with self.assertRaises(ValueError):

                    make_estimate(**{field: -1})

    def test_boolean_usage_rejected(self):

        with self.assertRaises(ValueError):

            make_estimate(input_tokens=True)

    def test_fractional_usage_rejected(self):

        with self.assertRaises(ValueError):

            make_estimate(output_tokens=100.5)

    def test_string_usage_rejected(self):

        with self.assertRaises(ValueError):

            make_estimate(input_tokens="10000")

    def test_total_mismatch(self):

        self.assertIsNone(
            make_estimate(total_tokens=12000)
        )

    def test_custom_pricing(self):

        pricing = ModelPricing(
            provider="mock",
            model="test-model",
            input_usd_per_million=Decimal("1"),
            output_usd_per_million=Decimal("2"),
            thinking_usd_per_million=Decimal("3"),
            pricing_date="2026-12-28",
            source_url="https://example.com/pricing",
        )

        result = make_estimate(
            provider="mock",
            model="test-model",
            pricing=pricing,
        )

        self.assertEqual(
            result.total_cost_usd,
            Decimal("0.0135"),
        )

    def test_mismatched_model_pricing(self):

        pricing = replace(
            get_model_pricing(PROVIDER, MODEL),
            model="different-model",
        )

        with self.assertRaises(ValueError):

            make_estimate(pricing=pricing)

    def test_mismatched_provider_pricing(self):

        pricing = replace(
            get_model_pricing(PROVIDER, MODEL),
            provider="different-provider",
        )

        with self.assertRaises(ValueError):

            make_estimate(pricing=pricing)

    def test_rounding_precision(self):

        self.assertEqual(
            round_cost(Decimal("0.000000015")),
            Decimal("0.00000002"),
        )

    def test_serializable_result(self):

        import json

        result = make_estimate().to_dict()

        encoded = json.dumps(
            result,
            allow_nan=False,
        )

        decoded = json.loads(encoded)

        self.assertEqual(
            decoded["total_cost_usd"],
            0.00675,
        )

    def test_pricing_provenance(self):

        result = make_estimate()

        pricing = get_model_pricing(
            PROVIDER,
            MODEL,
        )

        self.assertEqual(
            result.pricing_date,
            pricing.pricing_date,
        )

        self.assertEqual(
            result.pricing_source,
            pricing.source_url,
        )

    def test_cost_basis(self):

        self.assertEqual(
            make_estimate().basis,
            "standard_uncached_list_price",
        )

    def test_estimate_is_immutable(self):

        result = make_estimate()

        with self.assertRaises(FrozenInstanceError):

            result.total_cost_usd = Decimal("0")

    def test_repeatable_calculation(self):

        self.assertEqual(
            make_estimate(),
            make_estimate(),
        )

    def test_usage_not_mutated(self):

        usage = {
            "input_tokens": 10000,
            "output_tokens": 1000,
            "thinking_tokens": 500,
            "total_tokens": 11500,
        }

        original = usage.copy()

        make_estimate(**usage)

        self.assertEqual(
            usage,
            original,
        )


if __name__ == "__main__":

    unittest.main()
