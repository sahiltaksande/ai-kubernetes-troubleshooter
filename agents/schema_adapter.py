from copy import deepcopy

from agents.schemas import IncidentReport


def build_gemini_report_schema() -> dict:

    schema = deepcopy(
        IncidentReport.model_json_schema()
    )

    def normalize(value):

        if isinstance(value, dict):

            return {
                key: normalize(item)
                for key, item in value.items()
                if key != "additionalProperties"
            }

        if isinstance(value, list):

            return [
                normalize(item)
                for item in value
            ]

        return value

    return normalize(schema)
