import json
import unittest

from google.genai import types

from agents.context_accounting import (
    json_size,
    summarize_payload,
    measure_investigation_context,
    measure_report_context,
)

class TestContextAccounting(unittest.TestCase):

    def setUp(self):

        self.history = [
            types.Content(
                role="user",
                parts=[
                    types.Part.from_text(
                        text="Investigate application health."
                    )
                ],
            )
        ]

        self.tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(
                        name="list_pods",
                        description="List Kubernetes pods.",
                        parameters_json_schema={
                            "type": "object",
                            "properties": {},
                        },
                    )
                ]
            )
        ]

        self.system = "You are an AI SRE."

    def measure(self):

        return measure_investigation_context(
            self.history,
            self.tools,
            self.system,
            max_output_tokens=1024,
        )

    def test_utf8_byte_measurement(self):

        value = {"message": "मराठी"}

        self.assertEqual(
            json_size(value),
            len(
                json.dumps(
                    value,
                    ensure_ascii=False,
                ).encode("utf-8")
            ),
        )

    def test_component_reconciliation(self):

        result = self.measure()

        self.assertEqual(
            sum(result["component_bytes"].values())
            + result["framing_bytes"],
            result["total_payload_bytes"],
        )

    def test_legacy_estimate_preserved(self):

        payload = json.dumps(
            {
                "history": [
                    item.model_dump(mode="json")
                    for item in self.history
                ],
                "tools": [
                    tool.model_dump(mode="json")
                    for tool in self.tools
                ],
                "system": self.system,
            },
            ensure_ascii=False,
        )

        expected = (
            len(payload.encode("utf-8")) // 4
            + 1024
            + 512
        )

        self.assertEqual(
            self.measure()["estimated_total_tokens"],
            expected,
        )

    def test_output_reservation(self):

        self.assertEqual(
            self.measure()["reserved_output_tokens"],
            1024,
        )

    def test_safety_buffer(self):

        self.assertEqual(
            self.measure()["safety_buffer_tokens"],
            512,
        )

    def test_custom_safety_buffer(self):

        result = summarize_payload(
            {"prompt": "test"},
            max_output_tokens=100,
            safety_buffer=256,
        )

        self.assertEqual(
            result["safety_buffer_tokens"],
            256,
        )

    def test_invalid_output_limit(self):

        for value in (0, -1, True, 1.5, None):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    summarize_payload(
                        {},
                        max_output_tokens=value,
                    )

    def test_invalid_safety_buffer(self):

        for value in (-1, True, 1.5, None):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    summarize_payload(
                        {},
                        max_output_tokens=100,
                        safety_buffer=value,
                    )

    def test_initial_context_classification(self):

        result = self.measure()

        self.assertGreater(
            result["history"]["component_bytes"]
            ["initial_context"],
            0,
        )

    def test_message_count(self):

        self.assertEqual(
            self.measure()["history"]["message_count"],
            1,
        )

    def test_history_growth(self):

        before = self.measure()

        self.history.append(
            types.Content(
                role="model",
                parts=[
                    types.Part.from_function_call(
                        name="list_pods",
                        args={},
                    )
                ],
            )
        )

        after = self.measure()

        self.assertGreater(
            after["total_payload_bytes"],
            before["total_payload_bytes"],
        )

        self.assertEqual(
            after["history"]["message_count"],
            2,
        )

    def test_model_message_classification(self):

        self.history.append(
            types.Content(
                role="model",
                parts=[
                    types.Part.from_text(
                        text="Inspecting workloads."
                    )
                ],
            )
        )

        self.assertGreater(
            self.measure()["history"]
            ["component_bytes"]["model_messages"],
            0,
        )

    def test_tool_response_classification(self):

        self.history.append(
            types.Content(
                role="user",
                parts=[
                    types.Part.from_function_response(
                        name="list_pods",
                        response={
                            "success": True,
                            "evidence_id": "E1",
                            "data": [],
                        },
                    )
                ],
            )
        )

        result = self.measure()

        self.assertEqual(
            result["history"]["tool_response_count"],
            1,
        )

        self.assertGreater(
            result["history"]["component_bytes"]
            ["tool_responses"],
            0,
        )

    def test_history_byte_reconciliation(self):

        result = self.measure()

        history = result["history"]

        self.assertEqual(
            sum(history["component_bytes"].values())
            + history["framing_bytes"],
            result["component_bytes"]["history"],
        )

    def test_empty_history(self):

        self.history = []

        self.assertEqual(
            self.measure()["history"]["message_count"],
            0,
        )

    def test_empty_tools(self):

        self.tools = []

        self.assertEqual(
            self.measure()["component_bytes"]["tools"],
            2,
        )

    def test_report_context_components(self):

        result = measure_report_context(
            '{"diagnostic_evidence":[]}',
            "Generate an incident report.",
            {"type": "object"},
            max_output_tokens=1024,
        )

        self.assertEqual(
            set(result["component_bytes"]),
            {"prompt", "system", "schema"},
        )

    def test_report_legacy_estimate_preserved(self):

        prompt = '{"diagnostic_evidence":[]}'
        system = "Generate an incident report."
        schema = {"type": "object"}

        expected = (
            json_size({
                "prompt": prompt,
                "system": system,
                "schema": schema,
            }) // 4
            + 1024
            + 512
        )

        result = measure_report_context(
            prompt,
            system,
            schema,
            max_output_tokens=1024,
        )

        self.assertEqual(
            result["estimated_total_tokens"],
            expected,
        )

    def test_no_raw_content_in_accounting(self):

        self.system = "unique-private-test-content"

        result = self.measure()

        self.assertNotIn(
            self.system,
            json.dumps(result),
        )

    def test_history_not_modified(self):

        original = [
            item.model_dump(mode="json")
            for item in self.history
        ]

        self.measure()

        self.assertEqual(
            [
                item.model_dump(mode="json")
                for item in self.history
            ],
            original,
        )

if __name__ == "__main__":

    unittest.main()
