import os
import unittest

from dataclasses import FrozenInstanceError
from unittest.mock import patch

from agents.configuration.rag_settings import (
    AgentRAGSettings,
    parse_boolean,
)

class TestAgentRAGSettings(unittest.TestCase):

    def setUp(self):

        environment = patch.dict(
            os.environ,
            {},
            clear=True,
        )

        environment.start()

        self.addCleanup(environment.stop)

    def test_defaults(self):

        settings = AgentRAGSettings()

        self.assertTrue(settings.enabled)
        self.assertEqual(settings.timeout_seconds, 20)
        self.assertEqual(settings.max_requests, 1)
        self.assertEqual(settings.failure_mode, "continue")

    def test_environment_overrides(self):

        with patch.dict(
            os.environ,
            {
                "AGENT_RAG_ENABLED": "false",
                "AGENT_RAG_TIMEOUT_SECONDS": "10",
                "AGENT_RAG_MAX_REQUESTS": "1",
                "AGENT_RAG_FAILURE_MODE": "abort",
            },
        ):

            settings = AgentRAGSettings()

            self.assertFalse(settings.enabled)
            self.assertEqual(settings.timeout_seconds, 10)
            self.assertEqual(settings.failure_mode, "abort")

    def test_true_values(self):

        for value in ("true", "TRUE", "1", "yes"):

            with self.subTest(value=value):

                self.assertTrue(parse_boolean(value))

    def test_false_values(self):

        for value in ("false", "FALSE", "0", "no"):

            with self.subTest(value=value):

                self.assertFalse(parse_boolean(value))

    def test_invalid_boolean(self):

        with self.assertRaises(ValueError):

            parse_boolean("invalid")

    def test_invalid_enabled_type(self):

        with self.assertRaises(ValueError):

            AgentRAGSettings(enabled="false")

    def test_invalid_timeout(self):

        for value in (0, -1, 61, True, 1.5):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    AgentRAGSettings(
                        timeout_seconds=value
                    )

    def test_timeout_boundaries(self):

        for value in (1, 60):

            with self.subTest(value=value):

                settings = AgentRAGSettings(
                    timeout_seconds=value
                )

                self.assertEqual(
                    settings.timeout_seconds,
                    value,
                )

    def test_invalid_request_limit(self):

        for value in (0, -1, 2, True, 1.0):

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    AgentRAGSettings(
                        max_requests=value
                    )

    def test_invalid_failure_mode(self):

        with self.assertRaises(ValueError):

            AgentRAGSettings(
                failure_mode="ignore"
            )

    def test_invalid_environment_integer(self):

        with patch.dict(
            os.environ,
            {
                "AGENT_RAG_TIMEOUT_SECONDS": "invalid"
            },
        ):

            with self.assertRaises(ValueError):

                AgentRAGSettings()

    def test_immutable_settings(self):

        settings = AgentRAGSettings()

        with self.assertRaises(FrozenInstanceError):

            settings.enabled = False

if __name__ == "__main__":

    unittest.main()
