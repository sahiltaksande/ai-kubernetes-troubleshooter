import unittest

from unittest.mock import Mock

from agents.observability.metadata_policy import (
    is_allowed_attribute,
)

from agents.observability.instrumentation import (
    set_attributes,
    mark_error,
)


class TestMetadataPolicy(unittest.TestCase):

    def test_valid_integer(self):

        self.assertTrue(
            is_allowed_attribute(
                "sre.llm.total_tokens", 4107
            )
        )

    def test_valid_boolean(self):

        self.assertTrue(
            is_allowed_attribute(
                "sre.mcp.success", True
            )
        )

    def test_valid_duration(self):

        self.assertTrue(
            is_allowed_attribute(
                "sre.mcp.latency_ms", 25.5
            )
        )

    def test_valid_model(self):

        self.assertTrue(
            is_allowed_attribute(
                "gen_ai.request.model",
                "gemini-3.5-flash-lite",
            )
        )

    def test_valid_tool(self):

        self.assertTrue(
            is_allowed_attribute(
                "sre.mcp.tool_name",
                "list_pods",
            )
        )

    def test_unknown_attributes_rejected(self):

        for key in (
            "sre.raw_logs",
            "sre.prompt",
            "sre.evidence",
            "authorization",
            "api_key",
            "gen_ai.input.messages",
        ):

            with self.subTest(key=key):

                self.assertFalse(
                    is_allowed_attribute(
                        key, "SENSITIVE_DATA"
                    )
                )

    def test_sensitive_model_value_rejected(self):

        self.assertFalse(
            is_allowed_attribute(
                "gen_ai.request.model",
                "SENSITIVE_API_KEY",
            )
        )

    def test_unknown_tool_rejected(self):

        self.assertFalse(
            is_allowed_attribute(
                "sre.mcp.tool_name",
                "SENSITIVE_TOOL_ARGUMENT",
            )
        )

    def test_invalid_status_rejected(self):

        self.assertFalse(
            is_allowed_attribute(
                "sre.investigation.status",
                "SENSITIVE_ERROR_MESSAGE",
            )
        )

    def test_wrong_types_rejected(self):

        for value in (
            True, "100", 10.5, None, [100]
        ):

            with self.subTest(value=value):

                self.assertFalse(
                    is_allowed_attribute(
                        "sre.llm.total_tokens",
                        value,
                    )
                )

    def test_invalid_numbers_rejected(self):

        for value in (
            -1,
            float("nan"),
            float("inf"),
            float("-inf"),
            2 ** 100,
        ):

            with self.subTest(value=value):

                self.assertFalse(
                    is_allowed_attribute(
                        "sre.mcp.latency_ms",
                        value,
                    )
                )

    def test_score_threshold_validation(self):

        self.assertTrue(
            is_allowed_attribute(
                "sre.rag.score_threshold",
                0.6,
            )
        )

        self.assertFalse(
            is_allowed_attribute(
                "sre.rag.score_threshold",
                1.5,
            )
        )

    def test_only_allowed_metadata_recorded(self):

        span = Mock()

        set_attributes(span, {
            "sre.llm.total_tokens": 100,
            "sre.raw_logs": "SENSITIVE_LOGS",
            "gen_ai.request.model": "SECRET_KEY",
        })

        span.set_attribute.assert_called_once_with(
            "sre.llm.total_tokens",
            100,
        )

    def test_error_category_sanitized(self):

        span = Mock()

        mark_error(
            span,
            "SENSITIVE_EXCEPTION_CONTENT",
        )

        span.set_attribute.assert_called_once_with(
            "sre.error.category",
            "unknown",
        )


if __name__ == "__main__":
    unittest.main()
