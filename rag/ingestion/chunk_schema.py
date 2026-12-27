from uuid import UUID

from pydantic import Field

from rag.schemas import (
    StrictModel,
    NonEmptyString,
    RunbookMetadata,
)


class RunbookChunk(StrictModel):

    chunk_id: UUID

    metadata: RunbookMetadata

    source: NonEmptyString

    section: NonEmptyString

    chunk_index: int = Field(ge=0)

    content: NonEmptyString

    embedding_text: NonEmptyString

    document_hash: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    content_hash: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )
