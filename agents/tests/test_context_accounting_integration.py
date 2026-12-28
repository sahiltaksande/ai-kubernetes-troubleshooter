from unittest.mock import patch

from agents.tests import test_agent_tool_execution as tools


class TestContextAccountingIntegration(
    tools.TestAgentToolExecution
):

    async def run_investigation(self):

        self.generate_content.side_effect = [
            tools.make_response([
                ("list_pods", {})
            ]),
            tools.make_response([]),
        ]

        result = await self.agent.investigate(
            "Check application health."
        )

        self.assertEqual(
            result["status"],
            "completed",
        )

        return result

    def get_budget_checks(self, result, stage):

        return [
            entry
            for entry in result["trace"]
            if entry.get("type") == "budget_check"
            and entry.get("stage") == stage
        ]

    def assert_accounting_reconciles(self, accounting):

        self.assertEqual(
            sum(accounting["component_bytes"].values())
            + accounting["framing_bytes"],
            accounting["total_payload_bytes"],
        )

        self.assertEqual(
            accounting["estimated_input_tokens"]
            + accounting["reserved_output_tokens"]
            + accounting["safety_buffer_tokens"],
            accounting["estimated_total_tokens"],
        )

    async def test_context_accounting_in_budget_trace(self):

        result = await self.run_investigation()

        checks = self.get_budget_checks(
            result,
            "investigation",
        )

        self.assertEqual(len(checks), 2)

        for entry in checks:

            accounting = entry["context_accounting"]

            self.assertEqual(
                accounting["estimated_total_tokens"],
                entry["estimated_tokens"],
            )

            self.assert_accounting_reconciles(
                accounting
            )

        first = checks[0]["context_accounting"]
        second = checks[1]["context_accounting"]

        self.assertGreater(
            second["total_payload_bytes"],
            first["total_payload_bytes"],
        )

        self.assertEqual(
            first["history"]["message_count"],
            1,
        )

        self.assertEqual(
            second["history"]["message_count"],
            3,
        )

        self.assertEqual(
            first["history"]["tool_response_count"],
            0,
        )

        self.assertEqual(
            second["history"]["tool_response_count"],
            1,
        )

        self.assertEqual(
            first["component_bytes"]["system"],
            second["component_bytes"]["system"],
        )

        self.assertEqual(
            first["component_bytes"]["tools"],
            second["component_bytes"]["tools"],
        )

    async def test_investigation_measurement_reused(self):

        with patch.object(
            self.agent,
            "measure_context",
            wraps=self.agent.measure_context,
        ) as measurement:

            result = await self.run_investigation()

        checks = self.get_budget_checks(
            result,
            "investigation",
        )

        self.assertEqual(
            measurement.call_count,
            len(checks),
        )

    async def test_reserved_report_context(self):

        result = await self.run_investigation()

        checks = self.get_budget_checks(
            result,
            "investigation",
        )

        self.assertEqual(len(checks), 2)

        for entry in checks:

            accounting = entry[
                "reserved_report_context"
            ]

            self.assertEqual(
                accounting["estimated_total_tokens"],
                entry["estimated_report_tokens"],
            )

            self.assert_accounting_reconciles(
                accounting
            )

    async def test_final_report_context(self):

        result = await self.run_investigation()

        checks = self.get_budget_checks(
            result,
            "report_generation",
        )

        self.assertEqual(len(checks), 1)

        entry = checks[0]
        accounting = entry["context_accounting"]

        self.assertEqual(
            accounting["estimated_total_tokens"],
            entry["estimated_tokens"],
        )

        self.assertEqual(
            set(accounting["component_bytes"]),
            {"prompt", "system", "schema"},
        )

        self.assert_accounting_reconciles(
            accounting
        )

    async def test_report_measurement_count(self):

        with patch.object(
            self.agent,
            "measure_report_context",
            wraps=self.agent.measure_report_context,
        ) as measurement:

            result = await self.run_investigation()

        investigation_checks = self.get_budget_checks(
            result,
            "investigation",
        )

        report_checks = self.get_budget_checks(
            result,
            "report_generation",
        )

        self.assertEqual(
            measurement.call_count,
            len(investigation_checks)
            + len(report_checks),
        )
