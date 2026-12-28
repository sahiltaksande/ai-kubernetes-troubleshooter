import unittest

from agents.costing.comparison import (
    compare_cost,
    compare_evaluation_costs,
)

from agents.costing.combined_cost import (
    summarize_costs,
)


COST_FIELDS = (
    "llm_cost_usd",
    "embedding_cost_usd",
    "investigation_cost_usd",
    "judge_cost_usd",
    "evaluated_run_cost_usd",
)


def build_summary(
    values,
    currency="USD",
):

    summary = {
        "currency": currency,
        "investigations": len(values),
    }

    for field in COST_FIELDS:

        summary[field] = summarize_costs(
            values
        )

    return summary


class TestCostComparison(unittest.TestCase):

    def test_cost_reduction(self):

        result = compare_cost(
            0.02,
            0.015,
        )

        self.assertTrue(
            result["comparable"]
        )

        self.assertEqual(
            result["absolute_change"],
            -0.005,
        )

        self.assertEqual(
            result["savings_usd"],
            0.005,
        )

        self.assertEqual(
            result["savings_percent"],
            25.0,
        )

        self.assertEqual(
            result["relative_change_percent"],
            -25.0,
        )

    def test_cost_increase(self):

        result = compare_cost(
            0.01,
            0.015,
        )

        self.assertEqual(
            result["savings_usd"],
            -0.005,
        )

        self.assertEqual(
            result["savings_percent"],
            -50.0,
        )

    def test_unchanged_cost(self):

        result = compare_cost(
            0.01,
            0.01,
        )

        self.assertTrue(
            result["comparable"]
        )

        self.assertEqual(
            result["savings_percent"],
            0.0,
        )

    def test_unknown_baseline(self):

        result = compare_cost(
            None,
            0.01,
        )

        self.assertFalse(
            result["comparable"]
        )

        self.assertIsNone(
            result["savings_usd"]
        )

    def test_unknown_candidate(self):

        result = compare_cost(
            0.01,
            None,
        )

        self.assertFalse(
            result["comparable"]
        )

        self.assertIsNone(
            result["savings_percent"]
        )

    def test_both_unknown(self):

        result = compare_cost(
            None,
            None,
        )

        self.assertFalse(
            result["comparable"]
        )

        self.assertIsNone(
            result["absolute_change"]
        )

    def test_zero_baseline(self):

        result = compare_cost(
            0.0,
            0.001,
        )

        self.assertTrue(
            result["comparable"]
        )

        self.assertEqual(
            result["absolute_change"],
            0.001,
        )

        self.assertIsNone(
            result["savings_percent"]
        )

    def test_zero_candidate(self):

        result = compare_cost(
            0.01,
            0.0,
        )

        self.assertEqual(
            result["savings_percent"],
            100.0,
        )

    def test_both_zero(self):

        result = compare_cost(
            0.0,
            0.0,
        )

        self.assertTrue(
            result["comparable"]
        )

        self.assertEqual(
            result["savings_usd"],
            0.0,
        )

        self.assertIsNone(
            result["savings_percent"]
        )

    def test_monetary_precision(self):

        result = compare_cost(
            0.00000003,
            0.00000002,
        )

        self.assertEqual(
            result["savings_usd"],
            0.00000001,
        )

        self.assertEqual(
            result["savings_percent"],
            33.333333,
        )

    def test_invalid_baseline(self):

        for value in (
            True,
            -1,
            "0.01",
            float("nan"),
            float("inf"),
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    compare_cost(
                        value,
                        0.01,
                    )

    def test_invalid_candidate(self):

        for value in (
            False,
            -1,
            "0.01",
            float("nan"),
            float("inf"),
        ):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    compare_cost(
                        0.01,
                        value,
                    )

    def test_historical_baseline(self):

        result = compare_cost(
            0.0228573,
            0.0193824,
        )

        self.assertEqual(
            result["savings_usd"],
            0.0034749,
        )

        self.assertEqual(
            result["savings_percent"],
            15.202583,
        )


class TestEvaluationCostComparison(unittest.TestCase):

    def test_all_cost_components(self):

        baseline = build_summary([
            0.01,
            0.01,
        ])

        candidate = build_summary([
            0.007,
            0.008,
        ])

        result = compare_evaluation_costs(
            baseline,
            candidate,
        )

        self.assertEqual(
            set(result),
            set(COST_FIELDS),
        )

        for field in COST_FIELDS:

            self.assertTrue(
                result[field]["comparable"]
            )

            self.assertEqual(
                result[field]["savings_percent"],
                25.0,
            )

    def test_partial_candidate(self):

        baseline = build_summary([
            0.01,
            0.01,
        ])

        candidate = build_summary([
            0.005,
            None,
        ])

        result = compare_evaluation_costs(
            baseline,
            candidate,
        )

        for field in COST_FIELDS:

            self.assertFalse(
                result[field]["comparable"]
            )

    def test_partial_baseline(self):

        baseline = build_summary([
            0.01,
            None,
        ])

        candidate = build_summary([
            0.005,
            0.005,
        ])

        result = compare_evaluation_costs(
            baseline,
            candidate,
        )

        for field in COST_FIELDS:

            self.assertFalse(
                result[field]["comparable"]
            )

    def test_component_independence(self):

        baseline = build_summary([
            0.01,
            0.01,
        ])

        candidate = build_summary([
            0.005,
            0.005,
        ])

        candidate["embedding_cost_usd"] = (
            summarize_costs([
                None,
                None,
            ])
        )

        result = compare_evaluation_costs(
            baseline,
            candidate,
        )

        self.assertTrue(
            result["llm_cost_usd"]["comparable"]
        )

        self.assertFalse(
            result["embedding_cost_usd"]["comparable"]
        )

    def test_currency_mismatch(self):

        baseline = build_summary(
            [0.01],
            currency="USD",
        )

        candidate = build_summary(
            [0.01],
            currency="EUR",
        )

        with self.assertRaises(ValueError):

            compare_evaluation_costs(
                baseline,
                candidate,
            )

    def test_investigation_count_mismatch(self):

        baseline = build_summary([
            0.01,
            0.01,
        ])

        candidate = build_summary([
            0.01,
        ])

        with self.assertRaises(ValueError):

            compare_evaluation_costs(
                baseline,
                candidate,
            )

    def test_empty_summaries(self):

        baseline = build_summary([])

        candidate = build_summary([])

        result = compare_evaluation_costs(
            baseline,
            candidate,
        )

        for field in COST_FIELDS:

            self.assertFalse(
                result[field]["comparable"]
            )


if __name__ == "__main__":

    unittest.main()
