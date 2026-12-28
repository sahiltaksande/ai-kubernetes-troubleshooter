import json

from copy import deepcopy


CONTAINER_OPTIONAL_FIELDS = (
    "message",
    "exit_code",
    "last_termination",
)

TERMINATION_OPTIONAL_FIELDS = (
    "message",
    "started_at",
    "finished_at",
)

CONTAINER_TOOLS = frozenset({
    "list_pods",
    "get_pod_details",
})

PROJECTION_DESCRIPTION = (
    "Optional container fields with null values may be "
    "omitted. Omission does not establish healthy operation."
)


def serialized_size(value) -> int:
    """Measure UTF-8 JSON payload size."""

    return len(
        json.dumps(
            value,
            ensure_ascii=False,
        ).encode("utf-8")
    )


def compact_json(value) -> str:
    """Serialize JSON without unnecessary whitespace."""

    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
    )


def omit_optional_nulls(
    record: dict,
    fields: tuple,
) -> int:
    """
    Omit known nullable fields from complete schemas.

    Preserve unknown fields and incomplete schemas.
    """

    if not isinstance(record, dict):
        return 0

    if not all(field in record for field in fields):
        return 0

    removed = 0

    for field in fields:

        if record[field] is None:

            del record[field]
            removed += 1

    return removed


def compress_container(container: dict) -> int:

    if not isinstance(container, dict):
        return 0

    required = {
        "name",
        "ready",
        "restart_count",
        "reason",
        *CONTAINER_OPTIONAL_FIELDS,
    }

    if not required.issubset(container):
        return 0

    removed = 0

    termination = container.get("last_termination")

    if isinstance(termination, dict):

        if {"reason", "exit_code"}.issubset(termination):

            removed += omit_optional_nulls(
                termination,
                TERMINATION_OPTIONAL_FIELDS,
            )

    removed += omit_optional_nulls(
        container,
        CONTAINER_OPTIONAL_FIELDS,
    )

    return removed


def compress_pod(pod: dict) -> int:

    if not isinstance(pod, dict):
        return 0

    containers = pod.get("containers")

    if not isinstance(containers, list):
        return 0

    return sum(
        compress_container(container)
        for container in containers
    )


def compress_diagnostic_data(
    tool_name: str,
    data,
) -> int:

    if tool_name == "list_pods":

        if not isinstance(data, list):
            return 0

        return sum(
            compress_pod(pod)
            for pod in data
        )

    if tool_name == "get_pod_details":

        return compress_pod(data)

    return 0


def project_tool_response(
    tool_name: str,
    result: dict,
) -> dict:
    """
    Optimize LLM-facing diagnostic responses.

    Preserve original evidence and failed responses.
    Remove redundant transport metadata and known
    nullable container fields only when beneficial.
    """

    if not isinstance(tool_name, str) or not tool_name:
        raise ValueError("Invalid tool name.")

    if not isinstance(result, dict):
        raise TypeError(
            "Tool response must be a dictionary."
        )

    projected = deepcopy(result)

    if projected.get("success") is not True:
        return projected

    evidence_id = projected.get("evidence_id")

    if (
        not isinstance(evidence_id, str)
        or not evidence_id
        or projected.get("data") is None
    ):
        return projected

    if projected.get("tool") == tool_name:
        projected.pop("tool", None)

    if projected.get("error") is None:
        projected.pop("error", None)

    projected.pop("latency_ms", None)

    if tool_name not in CONTAINER_TOOLS:
        return projected

    if "evidence_projection" in projected:
        return projected

    candidate = deepcopy(projected)

    removed = compress_diagnostic_data(
        tool_name,
        candidate["data"],
    )

    if removed == 0:
        return projected

    candidate["evidence_projection"] = (
        PROJECTION_DESCRIPTION
    )

    # Include the explanatory metadata in the comparison.
    # Never increase payload size through compression.

    if serialized_size(candidate) < serialized_size(projected):

        return candidate

    return projected
