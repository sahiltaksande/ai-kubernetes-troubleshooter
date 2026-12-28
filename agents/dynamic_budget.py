from dataclasses import dataclass

from agents.configuration.agent_settings import (
    AgentSettings,
)

from agents.tool_selector import select_tools
from agents.mcp_client import ALLOWED_TOOLS


@dataclass(frozen=True)
class BudgetAllocation:

    profile: str
    max_llm_requests: int
    max_tool_calls: int
    max_total_tokens: int
    reason: str

    def to_dict(self) -> dict:

        return {
            "profile": self.profile,
            "max_llm_requests": self.max_llm_requests,
            "max_tool_calls": self.max_tool_calls,
            "max_total_tokens": self.max_total_tokens,
            "reason": self.reason,
        }


def full_allocation(
    limits: AgentSettings,
    *,
    reason: str,
) -> BudgetAllocation:

    return BudgetAllocation(
        profile="full",
        max_llm_requests=limits.max_llm_requests,
        max_tool_calls=limits.max_tool_calls,
        max_total_tokens=limits.max_total_tokens,
        reason=reason,
    )


def allocate_budget(
    incident: str,
    limits: AgentSettings,
) -> BudgetAllocation:

    if not isinstance(limits, AgentSettings):

        raise TypeError(
            "Invalid investigation settings."
        )

    if not isinstance(incident, str) or not incident.strip():

        raise ValueError(
            "Incident description must be nonempty."
        )

    if not limits.dynamic_budget_enabled:

        return full_allocation(
            limits,
            reason="dynamic_budget_disabled",
        )

    selection = select_tools(
        incident,
        ALLOWED_TOOLS,
        enabled=True,
    )

    if selection.profile in (
        "image_pull",
        "scheduling",
    ):

        profile = "simple"
        requests = 4
        tools = 5
        tokens = 12000

    elif selection.profile in (
        "memory",
        "crashloop",
        "cpu",
        "readiness",
    ):

        profile = "moderate"
        requests = 6
        tools = 8
        tokens = 16000

    else:

        return full_allocation(
            limits,
            reason="broad_or_unknown_incident",
        )

    return BudgetAllocation(
        profile=profile,
        max_llm_requests=min(
            requests,
            limits.max_llm_requests,
        ),
        max_tool_calls=min(
            tools,
            limits.max_tool_calls,
        ),
        max_total_tokens=min(
            tokens,
            limits.max_total_tokens,
        ),
        reason="initial_soft_allocation",
    )


def expand_budget(
    allocation: BudgetAllocation,
    limits: AgentSettings,
    *,
    reason: str,
) -> BudgetAllocation:

    full = full_allocation(
        limits,
        reason=reason,
    )

    if (
        allocation.max_llm_requests
        > full.max_llm_requests
        or allocation.max_tool_calls
        > full.max_tool_calls
        or allocation.max_total_tokens
        > full.max_total_tokens
    ):

        raise ValueError(
            "Allocation exceeds global limits."
        )

    if allocation.profile == "full":

        return allocation

    return full
