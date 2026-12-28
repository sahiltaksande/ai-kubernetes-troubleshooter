from agents.rag_schemas import AgentRAGResult


def summarize_rag(
    result: AgentRAGResult | None,
) -> dict:

    retrieval = (
        result.retrieval_metrics
        if result is not None
        else None
    )

    context = (
        result.context
        if result is not None
        else None
    )

    disabled = (
        result is not None
        and result.status == "disabled"
    )

    return {
        "status": (
            result.status
            if result is not None
            else "not_completed"
        ),
        "retrieval_requests": (
            result.retrieval_requests
            if result is not None
            else None
        ),
        "retrieval_latency_ms": (
            result.latency_ms
            if result is not None
            else None
        ),
        "embedding_requests": (
            retrieval.embedding_requests
            if retrieval is not None
            else 0 if disabled
            else None
        ),
        "embedding_api_attempts": (
            retrieval.embedding_api_attempts
            if retrieval is not None
            else 0 if disabled
            else None
        ),
        "embedding_input_tokens": (
            retrieval.embedding_input_tokens
            if retrieval is not None
            else 0 if disabled
            else None
        ),
        "estimated_embedding_cost_usd": (
            retrieval.estimated_embedding_cost_usd
            if retrieval is not None
            else 0.0 if disabled
            else None
        ),
        "embedding_latency_ms": (
            retrieval.embedding_latency_ms
            if retrieval is not None
            else None
        ),
        "vector_search_latency_ms": (
            retrieval.search_latency_ms
            if retrieval is not None
            else None
        ),
        "retrieved_chunks": (
            retrieval.returned_chunks
            if retrieval is not None
            else None
        ),
        "included_context_chunks": (
            context.metrics.included_chunks
            if context is not None
            else 0
        ),
        "context_characters": (
            context.metrics.context_characters
            if context is not None
            else 0
        ),
        "estimated_context_tokens": (
            context.metrics.estimated_tokens
            if context is not None
            else 0
        ),
        "available_runbook_references": (
            len(context.citations)
            if context is not None
            else 0
        ),
        "error_code": (
            result.error_code
            if result is not None
            else None
        ),
    }
