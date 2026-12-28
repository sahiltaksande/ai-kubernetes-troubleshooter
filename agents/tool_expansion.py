from agents.mcp_client import ALLOWED_TOOLS

from agents.tool_selector import (
    ToolSelection,
)


REASON_PROFILES = {
    "OOMKilled": "memory",
    "CrashLoopBackOff": "crashloop",
    "ImagePullBackOff": "image_pull",
    "ErrImagePull": "image_pull",
    "Unschedulable": "scheduling",
    "FailedScheduling": "scheduling",
}


def expand_to_full(
    selection: ToolSelection,
    available_tools,
    *,
    reason: str,
) -> ToolSelection:

    available = frozenset(
        available_tools
    ).intersection(ALLOWED_TOOLS)

    if not set(
        selection.selected_tools
    ).issubset(available):

        raise ValueError(
            "Previously selected tools are unavailable."
        )

    if set(selection.selected_tools) == available:

        return selection

    return ToolSelection(
        profile="full",
        selected_tools=tuple(sorted(available)),
        available_tool_count=len(available),
        reason=reason,
    )


def detect_container_profiles(data) -> frozenset:

    if isinstance(data, dict):

        pods = [data]

    elif isinstance(data, list):

        pods = data

    else:

        return frozenset()

    profiles = set()

    for pod in pods:

        if not isinstance(pod, dict):
            continue

        containers = pod.get("containers")

        if not isinstance(containers, list):
            continue

        for container in containers:

            if not isinstance(container, dict):
                continue

            reason = container.get("reason")

            if isinstance(reason, str):

                profile = REASON_PROFILES.get(
                    reason
                )

                if profile is not None:

                    profiles.add(profile)

    return frozenset(profiles)


def expand_from_response(
    selection: ToolSelection,
    available_tools,
    tool_name: str,
    response: dict,
) -> ToolSelection:

    if selection.profile == "full":

        return selection

    if tool_name not in selection.selected_tools:

        raise ValueError(
            "Tool was not selected for investigation."
        )

    if not isinstance(response, dict):

        raise TypeError(
            "Invalid diagnostic response."
        )

    if response.get("success") is not True:

        return expand_to_full(
            selection,
            available_tools,
            reason="diagnostic_tool_failure",
        )

    if tool_name not in (
        "list_pods",
        "get_pod_details",
    ):

        return selection

    detected = detect_container_profiles(
        response.get("data")
    )

    if detected - {selection.profile}:

        return expand_to_full(
            selection,
            available_tools,
            reason="unexpected_diagnostic_symptom",
        )

    return selection
