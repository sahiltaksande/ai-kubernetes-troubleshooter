import json

from copy import deepcopy
from pathlib import Path

from google.genai import types

from agents.context_accounting import (
    measure_investigation_context,
)
from agents.evidence_optimizer import (
    compact_json,
    project_tool_response,
)
from agents.prompts import SRE_SYSTEM_PROMPT
from agents.configuration.gemini_settings import (
    gemini_settings,
)


ROOT = Path(".local/agent-evaluation")
BENCHMARKS = ROOT / "benchmarks"


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def build_history(prompt):

    return [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=prompt)
            ],
        )
    ]


def append_exchange(
    history,
    name,
    arguments,
    response,
    call_id,
):

    call = types.Part.from_function_call(
        name=name,
        args=deepcopy(arguments),
    )

    call.function_call.id = call_id

    reply = types.Part.from_function_response(
        name=name,
        response=deepcopy(response),
    )

    reply.function_response.id = call_id

    history.extend([
        types.Content(
            role="model",
            parts=[call],
        ),
        types.Content(
            role="user",
            parts=[reply],
        ),
    ])


def measure(history, tools, system):

    return measure_investigation_context(
        history,
        tools,
        system,
        max_output_tokens=gemini_settings.max_tokens,
    )


def run_benchmark():

    baseline = load_json(
        BENCHMARKS
        / "pre-optimization-prompt-baseline.json"
    )

    # Find the original prompt without depending on
    # the baseline artifact's nested key structure.
    def find_original_prompt(value):

        if isinstance(value, str):

            if len(value.encode("utf-8")) == 3903:
                return value

        elif isinstance(value, dict):

            for item in value.values():

                found = find_original_prompt(item)

                if found is not None:
                    return found

        elif isinstance(value, list):

            for item in value:

                found = find_original_prompt(item)

                if found is not None:
                    return found

        return None

    original_system = find_original_prompt(baseline)

    assert original_system is not None

    import hashlib

    assert hashlib.sha256(
        original_system.encode("utf-8")
    ).hexdigest() == (
        "0efd6e1c9cbf75afa53404a42de21a748"
        "07d45d20e38fcb5f4f5b41d47cfb628"
    )

    artifact = load_json(
        ROOT / "mcp-oom-recovery.json"
    )

    evidence = artifact["evidence"]

    assert len(evidence) == 7

    original_evidence = deepcopy(evidence)

    # Identical synthetic tool declarations for
    # both benchmark variants.
    names = sorted({
        record["tool"]
        for record in evidence
    })

    tools = [
        types.Tool(
            function_declarations=[
                types.FunctionDeclaration(
                    name=name,
                    description=(
                        "Read-only diagnostic tool."
                    ),
                    parameters_json_schema={
                        "type": "object",
                        "properties": {},
                    },
                )
                for name in names
            ]
        )
    ]

    initial_payload = {
        "incident_description": (
            "Investigate application recovery "
            "after an OOM incident."
        )
    }

    original_history = build_history(
        json.dumps(
            initial_payload,
            ensure_ascii=False,
        )
    )

    optimized_history = build_history(
        compact_json(initial_payload)
    )

    measurements = []

    for index in range(len(evidence) + 1):

        before = measure(
            original_history,
            tools,
            original_system,
        )

        after = measure(
            optimized_history,
            tools,
            SRE_SYSTEM_PROMPT,
        )

        original_bytes = before[
            "total_payload_bytes"
        ]

        optimized_bytes = after[
            "total_payload_bytes"
        ]

        assert optimized_bytes < original_bytes

        assert (
            before["history"]["message_count"]
            == after["history"]["message_count"]
        )

        assert (
            before["history"]["tool_response_count"]
            == after["history"]["tool_response_count"]
        )

        row = {
            "simulated_request": index + 1,
            "evidence_records": index,
            "original_bytes": original_bytes,
            "optimized_bytes": optimized_bytes,
            "saved_bytes": (
                original_bytes - optimized_bytes
            ),
            "reduction_percent": round(
                (
                    original_bytes - optimized_bytes
                ) / original_bytes * 100,
                6,
            ),
            "original_estimated_input_tokens": (
                before["estimated_input_tokens"]
            ),
            "optimized_estimated_input_tokens": (
                after["estimated_input_tokens"]
            ),
        }

        measurements.append(row)

        if index == len(evidence):
            break

        record = evidence[index]

        response = {
            "tool": record["tool"],
            "success": True,
            "data": deepcopy(record["data"]),
            "error": None,
            "latency_ms": record["latency_ms"],
            "evidence_id": record["id"],
        }

        projected = project_tool_response(
            record["tool"],
            response,
        )

        for history, payload in (
            (original_history, response),
            (optimized_history, projected),
        ):

            append_exchange(
                history,
                record["tool"],
                record["arguments"],
                payload,
                f"benchmark-call-{index + 1}",
            )

    assert evidence == original_evidence

    original_total = sum(
        row["original_bytes"]
        for row in measurements
    )

    optimized_total = sum(
        row["optimized_bytes"]
        for row in measurements
    )

    result = {
        "stage": "180.6",
        "benchmark_type": (
            "synthetic_sequential_history_replay"
        ),
        "source": "mcp-oom-recovery.json",
        "simulated_requests": len(measurements),
        "evidence_records": len(evidence),
        "original_cumulative_bytes": original_total,
        "optimized_cumulative_bytes": optimized_total,
        "cumulative_bytes_saved": (
            original_total - optimized_total
        ),
        "cumulative_reduction_percent": round(
            (
                original_total - optimized_total
            ) / original_total * 100,
            6,
        ),
        "estimated_input_tokens_saved": sum(
            row["original_estimated_input_tokens"]
            - row["optimized_estimated_input_tokens"]
            for row in measurements
        ),
        "external_api_requests": 0,
        "original_evidence_unchanged": True,
        "live_validation": "pending",
        "measurements": measurements,
    }

    destination = (
        BENCHMARKS
        / "context-growth-result.json"
    )

    content = json.dumps(result, indent=2) + "\n"

    if destination.exists():

        assert destination.read_text(
            encoding="utf-8"
        ) == content

    else:

        with destination.open(
            "x",
            encoding="utf-8",
        ) as file:

            file.write(content)

    print(content)
    print("Saved:", destination)


if __name__ == "__main__":

    run_benchmark()
