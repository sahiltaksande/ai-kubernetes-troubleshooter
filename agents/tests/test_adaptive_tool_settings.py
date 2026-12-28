import os
import unittest

from unittest.mock import patch

from agents.configuration.agent_settings import (
    AgentSettings,
    read_boolean_env,
)


FLAG = "AGENT_ADAPTIVE_TOOLS_ENABLED"


class TestAdaptiveToolSettings(unittest.TestCase):

    def test_default_disabled(self):

        with patch.dict(os.environ, {}, clear=True):

            settings = AgentSettings()

            self.assertFalse(
                settings.adaptive_tools_enabled
            )

    def test_enabled_from_environment(self):

        with patch.dict(os.environ, {FLAG: "true"}):

            self.assertTrue(
                AgentSettings().adaptive_tools_enabled
            )

    def test_disabled_from_environment(self):

        with patch.dict(os.environ, {FLAG: "false"}):

            self.assertFalse(
                AgentSettings().adaptive_tools_enabled
            )

    def test_case_insensitive_true(self):

        with patch.dict(os.environ, {FLAG: "TRUE"}):

            self.assertTrue(
                AgentSettings().adaptive_tools_enabled
            )

    def test_case_insensitive_false(self):

        with patch.dict(os.environ, {FLAG: "FALSE"}):

            self.assertFalse(
                AgentSettings().adaptive_tools_enabled
            )

    def test_whitespace_normalization(self):

        with patch.dict(
            os.environ,
            {FLAG: "  true  "},
        ):

            self.assertTrue(
                AgentSettings().adaptive_tools_enabled
            )

    def test_invalid_environment_values(self):

        for value in (
            "yes",
            "no",
            "1",
            "0",
            "",
            "invalid",
        ):

            with self.subTest(value=value):

                with patch.dict(
                    os.environ,
                    {FLAG: value},
                ):

                    with self.assertRaises(ValueError):

                        AgentSettings()

    def test_explicit_boolean_override(self):

        with patch.dict(os.environ, {FLAG: "false"}):

            settings = AgentSettings(
                adaptive_tools_enabled=True
            )

            self.assertTrue(
                settings.adaptive_tools_enabled
            )

    def test_invalid_explicit_value(self):

        for value in ("true", 1, None):

            with self.subTest(value=value):

                with self.assertRaises(TypeError):

                    AgentSettings(
                        adaptive_tools_enabled=value
                    )

    def test_boolean_reader_default_true(self):

        with patch.dict(os.environ, {}, clear=True):

            self.assertTrue(
                read_boolean_env(FLAG, True)
            )

    def test_existing_budget_defaults_preserved(self):

        with patch.dict(os.environ, {}, clear=True):

            settings = AgentSettings()

            self.assertEqual(
                settings.max_llm_requests,
                8,
            )

            self.assertEqual(
                settings.max_tool_calls,
                12,
            )

            self.assertEqual(
                settings.max_total_tokens,
                20000,
            )

            self.assertEqual(
                settings.max_duration_seconds,
                180,
            )

    def test_existing_budget_validation_preserved(self):

        with self.assertRaises(ValueError):

            AgentSettings(
                max_total_tokens=0,
                adaptive_tools_enabled=True,
            )


if __name__ == "__main__":

    unittest.main()
