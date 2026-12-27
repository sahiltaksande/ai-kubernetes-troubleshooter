from typing import Literal

from pydantic import Field

from rag.schemas import (
    StrictModel,
    NonEmptyString,
)


class RunbookCitation(StrictModel):

    reference_id: str = Field(
        pattern=r"^R[1-9][0-9]*$",
    )

    chunk_id: NonEmptyString

    runbook_id: NonEmptyString

    title: NonEmptyString

    version: NonEmptyString

    section: NonEmptyString

    source: NonEmptyString

    score: float = Field(
        ge=-1,
        le=1,
    )


class ContextMetrics(StrictModel):

    retrieved_chunks: int = Field(ge=0)

    included_chunks: int = Field(ge=0)

    duplicate_chunks: int = Field(ge=0)

    budget_excluded_chunks: int = Field(ge=0)

    context_characters: int = Field(ge=0)

    max_context_characters: int = Field(ge=1)

    estimated_tokens: int = Field(ge=0)

    context_budget_utilization_percent: float = Field(
        ge=0,
        le=100,
    )


class RunbookContext(StrictModel):

    status: Literal[
        "completed",
        "partial",
        "no_results",
    ]

    context: NonEmptyString

    citations: list[RunbookCitation]

    metrics: ContextMetrics

    limitations: list[str]
