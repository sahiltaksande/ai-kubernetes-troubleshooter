import unittest

from agents.tool_validator import (
    ToolArgumentValidator,
    ToolArgumentError,
    ToolSchemaError
)


class TestToolArgumentValidator(unittest.TestCase):

    def setUp(self):

        self.schema = {
            "type": "object",
            "properties": {
                "pod_name": {
                    "type": "string",
                    "minLength": 1
                },
                "tail_lines": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 200
                },
                "previous": {
                    "type": "boolean"
                }
            },
            "required": ["pod_name"]
        }

        self.validator = ToolArgumentValidator(
            self.schema
        )

    def test_valid_arguments(self):

        arguments = {
            "pod_name": "postgres-0",
            "tail_lines": 50,
            "previous": False
        }

        self.assertEqual(
            self.validator.validate(arguments),
            arguments
        )

    def test_optional_arguments(self):

        self.assertEqual(
            self.validator.validate({
                "pod_name": "postgres-0"
            }),
            {"pod_name": "postgres-0"}
        )

    def test_missing_required_argument(self):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate({
                "tail_lines": 50
            })

    def test_invalid_argument_type(self):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate({
                "pod_name": 123
            })

    def test_unknown_argument(self):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate({
                "pod_name": "postgres-0",
                "namespace": "kube-system"
            })

    def test_excessive_log_lines(self):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate({
                "pod_name": "postgres-0",
                "tail_lines": 10000
            })

    def test_negative_log_lines(self):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate({
                "pod_name": "postgres-0",
                "tail_lines": -1
            })

    def test_empty_pod_name(self):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate({
                "pod_name": ""
            })

    def test_boolean_as_integer(self):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate({
                "pod_name": "postgres-0",
                "tail_lines": True
            })

    def test_string_as_boolean(self):

        with self.assertRaises(ToolArgumentError):
            self.validator.validate({
                "pod_name": "postgres-0",
                "previous": "false"
            })

    def test_non_object_arguments(self):

        for arguments in ([], "", 123, False):

            with self.subTest(arguments=arguments):

                with self.assertRaises(ToolArgumentError):
                    self.validator.validate(arguments)

    def test_no_argument_tool(self):

        validator = ToolArgumentValidator({
            "type": "object",
            "properties": {}
        })

        self.assertEqual(validator.validate(None), {})
        self.assertEqual(validator.validate({}), {})

    def test_no_argument_tool_rejects_parameters(self):

        validator = ToolArgumentValidator({
            "type": "object",
            "properties": {}
        })

        with self.assertRaises(ToolArgumentError):
            validator.validate({
                "namespace": "default"
            })

    def test_original_schema_not_modified(self):

        self.assertNotIn(
            "additionalProperties",
            self.schema
        )

    def test_invalid_schema(self):

        with self.assertRaises(ToolSchemaError):
            ToolArgumentValidator({
                "type": "invalid"
            })

    def test_safe_error_message(self):

        secret = "synthetic-sensitive-value"

        with self.assertRaises(ToolArgumentError) as error:

            self.validator.validate({
                "pod_name": "postgres-0",
                "unexpected": secret
            })

        self.assertNotIn(secret, str(error.exception))

    def test_arguments_are_copied(self):

        arguments = {
            "pod_name": "postgres-0"
        }

        validated = self.validator.validate(arguments)

        validated["pod_name"] = "another-pod"

        self.assertEqual(
            arguments["pod_name"],
            "postgres-0"
        )


if __name__ == "__main__":
    unittest.main()
