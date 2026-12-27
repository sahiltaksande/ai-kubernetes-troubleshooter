from typing import Literal

from pydantic import Field

from rag.schemas import (
    StrictModel,
    NonEmptyString,
)


class RetrievalFilters(StrictModel):

    category: Literal[
        "kubernetes",
        "observability",
        "policy",
    ] | None = None

    incident_type: NonEmptyString | None = None

    severity: Literal[
        "critical",
        "warning",
        "info",
    ] | None = None

    runbook_id: str | None = Field(
        default=None,
        pattern=r"^RB-[0-9]{3}$",
    )

    section: NonEmptyString | None = None


class RetrievedChunk(StrictModel):

    chunk_id: NonEmptyString

    runbook_id: NonEmptyString

    title: NonEmptyString

    version: NonEmptyString

    category: NonEmptyString

    incident_type: NonEmptyString

    severity: NonEmptyString

    section: NonEmptyString

    source: NonEmptyString

    content: NonEmptyString

    score: float = Field(
        ge=-1.0,
        le=1.0,
    )

    diagnostic_tools: list[str]

    approval_required: Literal[True]


class RetrievalMetrics(StrictModel):

    embedding_requests: int = Field(ge=0)

    embedding_api_attempts: int = Field(ge=0)

    embedding_latency_ms: float = Field(ge=0)

    search_latency_ms: float = Field(ge=0)

    total_latency_ms: float = Field(ge=0)

    requested_top_k: int = Field(ge=1)

    returned_chunks: int = Field(ge=0)

    score_threshold: float = Field(
        ge=0,
        le=1,
    )


class RetrievalResult(StrictModel):

    status: Literal[
        "completed",
        "no_results",
    ]

    query: NonEmptyString

    filters: RetrievalFilters

    chunks: list[RetrievedChunk]

    metrics: RetrievalMetrics
