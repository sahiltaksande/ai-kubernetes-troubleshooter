import math


ALLOWED_MODELS = frozenset({
    "gemini-3.5-flash-lite",
    "gemini-embedding-2",
})

ALLOWED_TOOLS = frozenset({
    "list_pods",
    "get_pod_details",
    "list_deployments",
    "get_pod_events",
    "get_pod_logs",
    "list_statefulsets",
    "get_pod_cpu_usage",
    "get_container_cpu_throttling",
    "get_pod_memory_usage",
    "get_container_restarts",
    "get_active_alerts",
    "get_recent_logs",
    "get_error_logs",
    "get_service_logs",
    "get_alertmanager_alerts",
    "get_alert_groups",
})

INVESTIGATION_STATUSES = frozenset({
    "completed",
    "incomplete",
    "failed",
    "timeout",
    "budget_exhausted",
    "rag_unavailable",
    "validation_failed",
    "rate_limited",
    "authentication_failed",
    "authorization_failed",
    "provider_unavailable",
    "provider_access_denied",
    "provider_request_failed",
    "provider_failed",
    "provider_error",
    "invalid_request",
    "unknown",
})

RAG_STATUSES = frozenset({
    "completed",
    "partial",
    "disabled",
    "no_results",
    "failed",
    "timeout",
    "not_completed",
})

ERROR_CATEGORIES = frozenset({
    "cancelled",
    "execution_failed",
    "investigation_failed",
    "tool_failed",
    "rag_timeout",
    "rag_failed",
    "unknown",
})

FINISH_REASONS = frozenset({
    "STOP",
    "MAX_TOKENS",
    "SAFETY",
    "RECITATION",
    "OTHER",
    "BLOCKLIST",
    "PROHIBITED_CONTENT",
    "SPII",
    "MALFORMED_FUNCTION_CALL",
    "UNKNOWN",
})

ENUM_ATTRIBUTES = {
    "sre.investigation.status":
        INVESTIGATION_STATUSES,

    "sre.investigation.provider":
        frozenset({"gemini", "bedrock", "mock"}),

    "sre.investigation.model":
        ALLOWED_MODELS,

    "gen_ai.request.model":
        ALLOWED_MODELS,

    "gen_ai.provider.name":
        frozenset({"google", "aws.bedrock"}),

    "gen_ai.operation.name":
        frozenset({"generate_content", "embeddings"}),

    "gen_ai.response.finish_reason":
        FINISH_REASONS,

    "sre.llm.stage":
        frozenset({"investigation", "report_generation"}),

    "sre.mcp.tool_name":
        ALLOWED_TOOLS,

    "sre.mcp.transport":
        frozenset({"stdio"}),

    "sre.rag.status":
        RAG_STATUSES,

    "sre.rag.context_status":
        RAG_STATUSES,

    "sre.rag.error_code":
        frozenset({
            "RAG_RETRIEVAL_FAILED",
            "RAG_TIMEOUT",
        }),

    "sre.error.category":
        ERROR_CATEGORIES,

    "db.system.name":
        frozenset({"qdrant"}),

    "db.operation.name":
        frozenset({"query_points"}),
}

BOOLEAN_ATTRIBUTES = frozenset({
    "sre.investigation.report_available",
    "sre.llm.usage_available",
    "sre.mcp.success",
    "sre.mcp.evidence_accepted",
})

INTEGER_ATTRIBUTES = frozenset({
    "sre.investigation.llm_requests",
    "sre.investigation.tool_calls",
    "sre.investigation.input_tokens",
    "sre.investigation.output_tokens",
    "sre.investigation.thinking_tokens",
    "sre.investigation.total_tokens",
    "sre.investigation.remaining_tokens",
    "sre.investigation.evidence_count",

    "gen_ai.usage.input_tokens",
    "gen_ai.usage.output_tokens",

    "sre.llm.thinking_tokens",
    "sre.llm.total_tokens",
    "sre.llm.requested_tool_calls",
    "sre.llm.request_number",

    "sre.mcp.request_number",

    "sre.rag.retrieval_requests",
    "sre.rag.cited_references",
    "sre.rag.embedding_requests",
    "sre.rag.embedding_api_attempts",
    "sre.rag.retrieved_chunks",
    "sre.rag.included_context_chunks",
    "sre.rag.included_chunks",
    "sre.rag.context_characters",
    "sre.rag.estimated_context_tokens",
    "sre.rag.available_runbook_references",
    "sre.rag.requested_top_k",
    "sre.rag.returned_points",
    "sre.rag.collection_dimensions",
    "sre.rag.collection_points",

    "sre.embedding.dimensions",
    "sre.embedding.input_characters",
    "sre.embedding.api_attempts",
})

DURATION_ATTRIBUTES = frozenset({
    "sre.investigation.duration_seconds",
    "sre.mcp.latency_ms",
    "sre.rag.retrieval_latency_ms",
    "sre.rag.embedding_latency_ms",
    "sre.rag.vector_search_latency_ms",
    "sre.embedding.latency_ms",
})

MAX_INTEGER = (2 ** 63) - 1


def is_allowed_attribute(key, value):

    if type(key) is not str:
        return False

    if key in ENUM_ATTRIBUTES:

        return (
            type(value) is str
            and value in ENUM_ATTRIBUTES[key]
        )

    if key in BOOLEAN_ATTRIBUTES:

        return type(value) is bool

    if key in INTEGER_ATTRIBUTES:

        return (
            type(value) is int
            and 0 <= value <= MAX_INTEGER
        )

    if key in DURATION_ATTRIBUTES:

        return (
            type(value) in (int, float)
            and 0 <= value <= MAX_INTEGER
            and math.isfinite(value)
        )

    if key == "sre.rag.score_threshold":

        return (
            type(value) in (int, float)
            and -1 <= value <= 1
            and math.isfinite(value)
        )

    return False
