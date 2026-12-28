import json


TOKEN_ESTIMATION_METHOD = "utf8_bytes_divided_by_4"
DEFAULT_SAFETY_BUFFER = 512


def json_size(value) -> int:

    return len(
        json.dumps(
            value,
            ensure_ascii=False,
        ).encode("utf-8")
    )


def validate_budget_values(
    max_output_tokens,
    safety_buffer,
):

    if (
        type(max_output_tokens) is not int
        or max_output_tokens <= 0
    ):

        raise ValueError(
            "Output token limit must be a positive integer."
        )

    if (
        type(safety_buffer) is not int
        or safety_buffer < 0
    ):

        raise ValueError(
            "Safety buffer must be a nonnegative integer."
        )


def summarize_payload(
    payload: dict,
    *,
    max_output_tokens: int,
    safety_buffer: int = DEFAULT_SAFETY_BUFFER,
) -> dict:

    validate_budget_values(
        max_output_tokens,
        safety_buffer,
    )

    total_bytes = json_size(payload)

    components = {
        key: json_size(value)
        for key, value in payload.items()
    }

    framing_bytes = (
        total_bytes - sum(components.values())
    )

    estimated_input_tokens = total_bytes // 4

    return {
        "estimation_method": TOKEN_ESTIMATION_METHOD,
        "component_bytes": components,
        "framing_bytes": framing_bytes,
        "total_payload_bytes": total_bytes,
        "estimated_input_tokens": estimated_input_tokens,
        "reserved_output_tokens": max_output_tokens,
        "safety_buffer_tokens": safety_buffer,
        "estimated_total_tokens": (
            estimated_input_tokens
            + max_output_tokens
            + safety_buffer
        ),
    }


def measure_investigation_context(
    history,
    tools,
    system_prompt: str,
    *,
    max_output_tokens: int,
    safety_buffer: int = DEFAULT_SAFETY_BUFFER,
) -> dict:

    serialized_history = [
        item.model_dump(mode="json")
        for item in history
    ]

    serialized_tools = [
        tool.model_dump(mode="json")
        for tool in tools
    ]

    payload = {
        "history": serialized_history,
        "tools": serialized_tools,
        "system": system_prompt,
    }

    summary = summarize_payload(
        payload,
        max_output_tokens=max_output_tokens,
        safety_buffer=safety_buffer,
    )

    history_components = {
        "initial_context": 0,
        "model_messages": 0,
        "tool_responses": 0,
        "other_messages": 0,
    }

    tool_response_count = 0

    for index, message in enumerate(serialized_history):

        parts = message.get("parts") or []

        response_count = sum(
            1
            for part in parts
            if part.get("function_response") is not None
        )

        tool_response_count += response_count

        if index == 0 and message.get("role") == "user":

            category = "initial_context"

        elif message.get("role") == "model":

            category = "model_messages"

        elif response_count:

            category = "tool_responses"

        else:

            category = "other_messages"

        history_components[category] += json_size(
            message
        )

    summary["history"] = {
        "message_count": len(serialized_history),
        "tool_response_count": tool_response_count,
        "component_bytes": history_components,
        "framing_bytes": (
            summary["component_bytes"]["history"]
            - sum(history_components.values())
        ),
    }

    return summary


def measure_report_context(
    prompt: str,
    system_prompt: str,
    schema: dict,
    *,
    max_output_tokens: int,
    safety_buffer: int = DEFAULT_SAFETY_BUFFER,
) -> dict:

    payload = {
        "prompt": prompt,
        "system": system_prompt,
        "schema": schema,
    }

    return summarize_payload(
        payload,
        max_output_tokens=max_output_tokens,
        safety_buffer=safety_buffer,
    )
