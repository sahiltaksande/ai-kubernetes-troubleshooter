import unittest
from unittest.mock import patch

import httpx

from tools import prometheus_tools


class ToolRegistry:

    def __init__(self):
        self.tools = {}

    def tool(self):
        def register(function):
            self.tools[function.__name__] = function
            return function
        return register


def metric(value, pod="sre-test-cpu", container="application"):
    return {
        "metric": {
            "pod": pod,
            "container": container
        },
        "value": [1798376335, str(value)]
    }


class TestCPUThrottling(unittest.TestCase):

    def setUp(self):
        registry = ToolRegistry()

        prometheus_tools.register_prometheus_tools(registry)

        self.tool = registry.tools[
            "get_container_cpu_throttling"
        ]

    def execute(self, results):
        with patch.object(
            prometheus_tools,
            "query_prometheus",
            return_value=results
        ):
            return self.tool()

    def test_valid_throttling_percentage(self):
        result = self.execute([metric(99.33257)])

        self.assertEqual(result, [{
            "pod": "sre-test-cpu",
            "container": "application",
            "cpu_throttled_periods_percent": 99.33,
            "window_minutes": 5
        }])

    def test_zero_throttling(self):
        result = self.execute([metric(0)])

        self.assertEqual(
            result[0]["cpu_throttled_periods_percent"],
            0
        )

    def test_full_throttling(self):
        result = self.execute([metric(100)])

        self.assertEqual(
            result[0]["cpu_throttled_periods_percent"],
            100
        )

    def test_missing_metrics(self):
        self.assertEqual(self.execute([]), [])

    def test_non_finite_values(self):
        result = self.execute([
            metric("NaN"),
            metric("+Inf"),
            metric("-Inf")
        ])

        self.assertEqual(result, [])

    def test_out_of_range_values(self):
        result = self.execute([
            metric(-1),
            metric(101)
        ])

        self.assertEqual(result, [])

    def test_mixed_valid_and_invalid_metrics(self):
        result = self.execute([
            metric("NaN", pod="invalid-pod"),
            metric(85.456, pod="valid-pod"),
            metric(101, pod="invalid-pod-2")
        ])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["pod"], "valid-pod")
        self.assertEqual(
            result[0]["cpu_throttled_periods_percent"],
            85.46
        )

    def test_multiple_containers(self):
        result = self.execute([
            metric(95, container="application"),
            metric(2, container="sidecar")
        ])

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["container"], "application")
        self.assertEqual(result[1]["container"], "sidecar")

    def test_fixed_query_security(self):
        with patch.object(
            prometheus_tools,
            "query_prometheus",
            return_value=[]
        ) as query:

            self.tool()

            query.assert_called_once()

            expression = query.call_args.args[0]

            self.assertEqual(
                expression.count('namespace="devsecops"'),
                2
            )

            self.assertEqual(expression.count("[5m]"), 2)

            self.assertIn(
                "container_cpu_cfs_throttled_periods_total",
                expression
            )

            self.assertIn(
                "container_cpu_cfs_periods_total",
                expression
            )

            self.assertIn("> 0", expression)

    def test_prometheus_failure(self):
        with patch.object(
            prometheus_tools,
            "query_prometheus",
            side_effect=httpx.ConnectError(
                "Synthetic connection failure"
            )
        ):
            with self.assertRaises(Exception) as context:
                self.tool()

            self.assertNotIn(
                "Synthetic connection failure",
                str(context.exception)
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
