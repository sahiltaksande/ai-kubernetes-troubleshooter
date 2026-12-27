from agents.rag_schemas import AgentRAGResult

from rag.retrieval.schemas import (
    RetrievedChunk,
    RetrievalResult,
    RetrievalFilters,
    RetrievalMetrics,
)

from rag.retrieval.context_builder import (
    RunbookContextBuilder,
)


def make_rag_result():

    chunk = RetrievedChunk(
        chunk_id="synthetic-chunk-001",
        runbook_id="RB-003",
        title="Container OOMKilled",
        version="1.0.0",
        category="kubernetes",
        incident_type="oom_killed",
        severity="critical",
        section="Diagnostic Procedure",
        source="synthetic-test-runbook.md",
        content=(
            "Inspect container termination reason "
            "and configured memory limits. "
            "Correlate with live memory metrics."
        ),
        score=0.85,
        diagnostic_tools=[
            "get_pod_details",
            "get_pod_memory_usage"
        ],
        approval_required=True
    )

    retrieval = RetrievalResult(
        status="completed",
        query="Investigate OOMKilled",
        filters=RetrievalFilters(),
        chunks=[chunk],
        metrics=RetrievalMetrics(
            embedding_requests=1,
            embedding_api_attempts=1,
            embedding_latency_ms=100.0,
            search_latency_ms=10.0,
            total_latency_ms=120.0,
            requested_top_k=7,
            returned_chunks=1,
            score_threshold=0.60
        )
    )

    context = RunbookContextBuilder().build(
        retrieval
    )

    return AgentRAGResult(
        status=context.status,
        context=context,
        retrieval_metrics=retrieval.metrics,
        retrieval_requests=1,
        latency_ms=125.0,
        limitations=list(context.limitations)
    )
