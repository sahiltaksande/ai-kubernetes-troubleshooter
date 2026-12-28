import re

from dataclasses import dataclass
from types import MappingProxyType

from agents.mcp_client import ALLOWED_TOOLS


CORE_TOOLS = frozenset({
    "list_pods",
    "get_pod_details",
    "list_deployments",
    "get_pod_events",
    "get_active_alerts",
    "get_alertmanager_alerts",
})


PROFILE_TOOLS = MappingProxyType({

    "memory": frozenset({
        "get_pod_memory_usage",
        "get_container_restarts",
        "get_pod_logs",
        "get_error_logs",
        "get_service_logs",
    }),

    "crashloop": frozenset({
        "get_container_restarts",
        "get_pod_logs",
        "get_recent_logs",
        "get_error_logs",
        "get_service_logs",
        "get_pod_memory_usage",
    }),

    "image_pull": frozenset({
        "list_statefulsets",
    }),

    "cpu": frozenset({
        "get_pod_cpu_usage",
        "get_container_cpu_throttling",
        "get_pod_logs",
    }),

    "scheduling": frozenset({
        "list_statefulsets",
    }),

    "readiness": frozenset({
        "get_pod_logs",
        "get_error_logs",
        "get_service_logs",
        "get_container_restarts",
    }),
})


PROFILE_PATTERNS = MappingProxyType({

    "memory": (
        r"\boomkilled\b",
        r"\boom\b",
        r"\bout[\s-]+of[\s-]+memory\b",
        r"\bmemory\s+(?:pressure|limit|usage)\b",
    ),

    "crashloop": (
        r"\bcrashloopbackoff\b",
        r"\bcrash[\s-]+loop\b",
        r"\bcontainer\s+crash(?:es|ing)?\b",
    ),

    "image_pull": (
        r"\bimagepullbackoff\b",
        r"\berrimagepull\b",
        r"\bimage[\s-]+pull\b",
    ),

    "cpu": (
        r"\bcpu\s+throttl(?:e|ed|ing)\b",
        r"\bcpu\s+saturation\b",
        r"\bhigh\s+cpu\b",
        r"\bcpu\s+usage\b",
    ),

    "scheduling": (
        r"\bunschedulable\b",
        r"\bfailedscheduling\b",
        r"\bscheduling\s+(?:failure|failed)\b",
        r"\binsufficient\s+cpu\b",
        r"\bnode\s+selector\b",
    ),

    "readiness": (
        r"\breadiness\s+probe\b",
        r"\bnot[\s-]+ready\b",
        r"\breadiness\s+failure\b",
    ),
})


BROAD_INVESTIGATION_PATTERNS = (
    r"\bhealth[\s-]+check\b",
    r"\boverall\s+health\b",
    r"\bcluster\s+health\b",
    r"\brecover(?:y|ed|ing)?\b",
    r"\bresolved\b",
    r"\brollback\b",
    r"\bmultiple\s+incidents\b",
    r"\bunknown\s+root\s+cause\b",
)


@dataclass(frozen=True)
class ToolSelection:

    profile: str
    selected_tools: tuple[str, ...]
    available_tool_count: int
    reason: str

    @property
    def selected_tool_count(self) -> int:

        return len(self.selected_tools)

    @property
    def excluded_tool_count(self) -> int:

        return (
            self.available_tool_count
            - self.selected_tool_count
        )

    def to_dict(self) -> dict:

        return {
            "profile": self.profile,
            "reason": self.reason,
            "selected_tools": list(self.selected_tools),
            "available_tool_count": (
                self.available_tool_count
            ),
            "selected_tool_count": (
                self.selected_tool_count
            ),
            "excluded_tool_count": (
                self.excluded_tool_count
            ),
        }


def matches_any(text: str, patterns) -> bool:

    return any(
        re.search(
            pattern,
            text,
            flags=re.IGNORECASE,
        )
        is not None
        for pattern in patterns
    )


def select_tools(
    incident: str,
    available_tools,
    *,
    enabled: bool = True,
) -> ToolSelection:

    if (
        not isinstance(incident, str)
        or not incident.strip()
    ):

        raise ValueError(
            "Incident description must be nonempty."
        )

    if type(enabled) is not bool:

        raise TypeError(
            "Tool selection flag must be boolean."
        )

    if isinstance(available_tools, (str, bytes)):

        raise TypeError(
            "Available tools must be a collection."
        )

    available = frozenset(
        available_tools
    ).intersection(ALLOWED_TOOLS)

    def full_selection(reason):

        return ToolSelection(
            profile="full",
            selected_tools=tuple(sorted(available)),
            available_tool_count=len(available),
            reason=reason,
        )

    if not enabled:

        return full_selection("selection_disabled")

    if matches_any(
        incident,
        BROAD_INVESTIGATION_PATTERNS,
    ):

        return full_selection("broad_investigation")

    profiles = [
        profile
        for profile, patterns
        in PROFILE_PATTERNS.items()
        if matches_any(incident, patterns)
    ]

    if not profiles:

        return full_selection("unknown_incident")

    if len(profiles) != 1:

        return full_selection("ambiguous_incident")

    profile = profiles[0]

    required = CORE_TOOLS | PROFILE_TOOLS[profile]

    if not required.issubset(available):

        return full_selection("incomplete_tool_registry")

    return ToolSelection(
        profile=profile,
        selected_tools=tuple(sorted(required)),
        available_tool_count=len(available),
        reason="specialized_profile",
    )
