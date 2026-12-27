import json

from agents.rag_schemas import AgentRAGResult


def build_investigation_prompt(
    incident: str,
    rag_result: AgentRAGResult,
) -> str:

    if (
        not isinstance(incident, str)
        or not incident.strip()
    ):

        raise ValueError(
            "Incident description must be nonempty."
        )

    if not isinstance(
        rag_result,
        AgentRAGResult,
    ):

        raise TypeError(
            "Invalid RAG result."
        )

    payload = {
        "incident_description": incident,
    }

    if (
        rag_result.status in ("completed", "partial")
        and rag_result.context is not None
        and rag_result.context.citations
    ):

        payload["operational_runbook_knowledge"] = {
            "classification": "advisory_only",
            "context": rag_result.context.context,
        }

    return json.dumps(
        payload,
        ensure_ascii=False,
    )
