from copy import deepcopy

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError


ALLOWED_SERVICES = (
    "frontend",
    "user-service",
    "product-service",
    "order-service",
    "postgres"
)

DNS_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"

PARAMETER_POLICIES = {
    "pod_name": {
        "type": "string",
        "minLength": 1,
        "maxLength": 253,
        "pattern": rf"^{DNS_LABEL}(?:\.{DNS_LABEL})*$"
    },
    "container": {
        "type": "string",
        "minLength": 1,
        "maxLength": 63,
        "pattern": rf"^{DNS_LABEL}$"
    },
    "tail_lines": {
        "type": "integer",
        "minimum": 1,
        "maximum": 200
    },
    "minutes": {
        "type": "integer",
        "minimum": 1,
        "maximum": 120
    },
    "limit": {
        "type": "integer",
        "minimum": 1,
        "maximum": 100
    },
    "previous": {
        "type": "boolean"
    },
    "service": {
        "type": "string",
        "enum": list(ALLOWED_SERVICES)
    }
}


class ToolArgumentError(ValueError):
    """Raised when arguments violate validation policy."""


class ToolSchemaError(ValueError):
    """Raised when a tool exposes an invalid schema."""


class ToolArgumentValidator:

    def __init__(self, schema: dict):

        if not isinstance(schema, dict):
            raise ToolSchemaError("Invalid tool schema.")

        self.schema = deepcopy(schema)

        if self.schema.get("type") != "object":
            raise ToolSchemaError(
                "Tool schema must describe an object."
            )

        self.schema["additionalProperties"] = False

        properties = self.schema.get("properties", {})

        for name, policy in PARAMETER_POLICIES.items():

            if name in properties:

                properties[name] = {
                    "allOf": [
                        properties[name],
                        deepcopy(policy)
                    ]
                }

        try:
            Draft202012Validator.check_schema(self.schema)

        except SchemaError:
            raise ToolSchemaError(
                "Invalid tool input schema."
            ) from None

        self.validator = Draft202012Validator(self.schema)

    def validate(self, arguments: dict | None) -> dict:

        if arguments is None:
            arguments = {}

        if not isinstance(arguments, dict):
            raise ToolArgumentError(
                "Tool arguments must be an object."
            )

        for name in ("pod_name", "container"):

            value = arguments.get(name)

            if isinstance(value, str):
                if "\n" in value or "\r" in value:
                    raise ToolArgumentError(
                        "Invalid resource name."
                    )

        if not self.validator.is_valid(arguments):
            raise ToolArgumentError(
                "Tool arguments failed schema validation."
            )

        return deepcopy(arguments)
