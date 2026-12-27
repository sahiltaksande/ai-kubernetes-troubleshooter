import os
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dotenv import load_dotenv

from agents.configuration.agent_settings import (
    AgentSettings,
    PROJECT_ROOT
)


class TestAgentSettings(unittest.TestCase):

    def test_default_settings(self):

        with patch.dict(os.environ, {}, clear=True):

            settings = AgentSettings()

            self.assertEqual(settings.max_llm_requests, 8)
            self.assertEqual(settings.max_tool_calls, 12)
            self.assertEqual(settings.max_total_tokens, 20000)
            self.assertEqual(settings.max_duration_seconds, 180)

    def test_environment_overrides(self):

        environment = {
            "AGENT_MAX_LLM_REQUESTS": "5",
            "AGENT_MAX_TOOL_CALLS": "6",
            "AGENT_MAX_TOTAL_TOKENS": "10000",
            "AGENT_MAX_DURATION_SECONDS": "90"
        }

        with patch.dict(os.environ, environment, clear=True):

            settings = AgentSettings()

            self.assertEqual(settings.max_llm_requests, 5)
            self.assertEqual(settings.max_tool_calls, 6)
            self.assertEqual(settings.max_total_tokens, 10000)
            self.assertEqual(settings.max_duration_seconds, 90)

    def test_zero_limits_rejected(self):

        for name in (
            "max_llm_requests",
            "max_tool_calls",
            "max_total_tokens",
            "max_duration_seconds"
        ):

            with self.subTest(limit=name):

                with self.assertRaises(ValueError):
                    AgentSettings(**{name: 0})

    def test_negative_limits_rejected(self):

        for name in (
            "max_llm_requests",
            "max_tool_calls",
            "max_total_tokens",
            "max_duration_seconds"
        ):

            with self.subTest(limit=name):

                with self.assertRaises(ValueError):
                    AgentSettings(**{name: -1})

    def test_invalid_environment_value(self):

        with patch.dict(
            os.environ,
            {"AGENT_MAX_TOTAL_TOKENS": "invalid"},
            clear=True
        ):

            with self.assertRaises(ValueError):
                AgentSettings()

    def test_project_root_resolution(self):

        self.assertTrue(PROJECT_ROOT.is_absolute())

        self.assertTrue(
            (PROJECT_ROOT / "agents").is_dir()
        )

        self.assertTrue(
            (PROJECT_ROOT / "mcp-server").is_dir()
        )

    def test_dotenv_configuration(self):

        with TemporaryDirectory() as directory:

            env_file = Path(directory) / ".env"

            env_file.write_text(
                "AGENT_MAX_LLM_REQUESTS=4\n",
                encoding="utf-8"
            )

            with patch.dict(os.environ, {}, clear=True):

                load_dotenv(env_file, override=False)

                settings = AgentSettings()

                self.assertEqual(
                    settings.max_llm_requests, 4
                )

    def test_environment_takes_precedence_over_dotenv(self):

        with TemporaryDirectory() as directory:

            env_file = Path(directory) / ".env"

            env_file.write_text(
                "AGENT_MAX_LLM_REQUESTS=4\n",
                encoding="utf-8"
            )

            with patch.dict(
                os.environ,
                {"AGENT_MAX_LLM_REQUESTS": "6"},
                clear=True
            ):

                load_dotenv(env_file, override=False)

                settings = AgentSettings()

                self.assertEqual(
                    settings.max_llm_requests, 6
                )


if __name__ == "__main__":
    unittest.main()
