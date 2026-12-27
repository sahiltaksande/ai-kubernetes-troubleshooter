import unittest

from unittest.mock import MagicMock
from google.genai.errors import APIError

from agents.provider_errors import classify_provider_error


class TestProviderErrors(unittest.TestCase):

    def classify(self, code):

        error = MagicMock(spec=APIError)
        error.code = code
        error.message = "Synthetic sensitive provider details."

        return classify_provider_error(error)

    def test_rate_limit(self):
        self.assertEqual(self.classify(429)[0], "rate_limited")

    def test_authentication_failure(self):
        self.assertEqual(
            self.classify(401)[0],
            "provider_access_denied"
        )

    def test_permission_failure(self):
        self.assertEqual(
            self.classify(403)[0],
            "provider_access_denied"
        )

    def test_invalid_request(self):
        self.assertEqual(
            self.classify(400)[0],
            "provider_request_failed"
        )

    def test_model_not_found(self):
        self.assertEqual(
            self.classify(404)[0],
            "provider_request_failed"
        )

    def test_provider_server_error(self):

        for code in (500, 502, 503, 504):

            with self.subTest(code=code):
                self.assertEqual(
                    self.classify(code)[0],
                    "provider_unavailable"
                )

    def test_unknown_provider_error(self):
        self.assertEqual(
            self.classify(418)[0],
            "provider_failed"
        )

    def test_non_provider_error(self):
        self.assertIsNone(
            classify_provider_error(RuntimeError("Failure"))
        )

    def test_sensitive_error_not_exposed(self):
        self.assertNotIn(
            "Synthetic sensitive",
            str(self.classify(429))
        )


if __name__ == "__main__":
    unittest.main()
