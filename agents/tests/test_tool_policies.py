import unittest

from agents.tool_validator import (
    ToolArgumentValidator,
    ToolArgumentError,
    ALLOWED_SERVICES
)


class TestToolPolicies(unittest.TestCase):

    def setUp(self):

        self.validator = ToolArgumentValidator({
            "type": "object",
            "properties": {
                "pod_name": {"type": "string"},
                "container": {"type": "string"},
                "tail_lines": {"type": "integer"},
                "minutes": {"type": "integer"},
                "limit": {"type": "integer"},
                "previous": {"type": "boolean"},
                "service": {"type": "string"}
            }
        })

    def reject(self, arguments):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate(arguments)

    def test_valid_pod_names(self):

        for name in (
            "postgres-0",
            "user-service-123-abc",
            "test.example"
        ):
            with self.subTest(name=name):
                self.validator.validate({"pod_name": name})

    def test_invalid_pod_names(self):

        for name in (
            "",
            "../secrets",
            "pod/name",
            "POD",
            "pod name",
            "-pod",
            "pod-",
            "pod\n",
            "a" * 254
        ):
            with self.subTest(name=name):
                self.reject({"pod_name": name})

    def test_valid_container_name(self):

        self.validator.validate({
            "container": "postgres"
        })

    def test_invalid_container_names(self):

        for name in ("", "a.b", "../test", "a" * 64):
            with self.subTest(name=name):
                self.reject({"container": name})

    def test_valid_numeric_boundaries(self):

        for parameter, maximum in (
            ("tail_lines", 200),
            ("minutes", 120),
            ("limit", 100)
        ):
            for value in (1, maximum):
                with self.subTest(parameter=parameter, value=value):
                    self.validator.validate({
                        parameter: value
                    })

    def test_invalid_numeric_boundaries(self):

        for parameter, maximum in (
            ("tail_lines", 200),
            ("minutes", 120),
            ("limit", 100)
        ):
            for value in (-1, 0, maximum + 1, 1000000, True):
                with self.subTest(parameter=parameter, value=value):
                    self.reject({parameter: value})

    def test_allowed_services(self):

        for service in ALLOWED_SERVICES:
            with self.subTest(service=service):
                self.validator.validate({
                    "service": service
                })

    def test_unauthorized_services(self):

        for service in (
            "",
            "kube-apiserver",
            "kube-system",
            ".*",
            "unknown-service"
        ):
            with self.subTest(service=service):
                self.reject({"service": service})

    def test_original_constraints_preserved(self):

        validator = ToolArgumentValidator({
            "type": "object",
            "properties": {
                "tail_lines": {
                    "type": "integer",
                    "maximum": 20
                }
            }
        })

        validator.validate({"tail_lines": 20})

        with self.assertRaises(ToolArgumentError):
            validator.validate({"tail_lines": 21})

    def test_unknown_arguments_rejected(self):

        self.reject({"namespace": "kube-system"})


if __name__ == "__main__":
    unittest.main()
