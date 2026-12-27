from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from rag.retrieval.context_schemas import (
    RunbookContext,
)

from rag.retrieval.schemas import (
    RetrievalMetrics,
)


class AgentRAGResult(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
    )

    status: Literal[
        "disabled",
        "completed",
        "partial",
        "no_results",
        "failed",
        "timeout",
    ]

    context: RunbookContext | None = None

    retrieval_metrics: RetrievalMetrics | None = None

    retrieval_requests: int = Field(
        default=0,
        ge=0,
        le=1,
    )

    latency_ms: float = Field(
        default=0.0,
        ge=0,
    )

    error_code: Literal[
        "RAG_RETRIEVAL_FAILED",
        "RAG_TIMEOUT",
    ] | None = None

    limitations: list[str] = Field(
        default_factory=list,
    )
