import hashlib
import re
from uuid import UUID, uuid5

from rag.configuration.chunking_settings import (
    ChunkingSettings,
    chunking_settings,
)

from rag.ingestion.chunk_schema import (
    RunbookChunk,
)

from rag.ingestion.document_loader import (
    REQUIRED_SECTIONS,
)

from rag.schemas import RunbookDocument


CHUNK_NAMESPACE = UUID(
    "c37a5c0a-52e4-4b25-a719-3852ef2180f1"
)


class ChunkingError(ValueError):
    pass


def split_sections(
    content: str,
) -> list[tuple[str, str]]:

    sections = []

    current_section = None
    current_lines = []

    for line in content.splitlines():

        match = re.match(
            r"^##\s+(.+?)\s*$",
            line,
        )

        if match:

            if current_section is not None:

                sections.append((
                    current_section,
                    "\n".join(current_lines).strip(),
                ))

            current_section = match.group(1)
            current_lines = []

        elif current_section is not None:

            current_lines.append(line)

    if current_section is not None:

        sections.append((
            current_section,
            "\n".join(current_lines).strip(),
        ))

    if not sections:

        raise ChunkingError(
            "No operational sections found."
        )

    headings = [
        section
        for section, _ in sections
    ]

    if len(headings) != len(set(headings)):

        raise ChunkingError(
            "Duplicate section headings."
        )

    missing = set(REQUIRED_SECTIONS) - set(headings)

    if missing:

        raise ChunkingError(
            "Missing required sections: "
            + ", ".join(sorted(missing))
        )

    for section, body in sections:

        if not body:

            raise ChunkingError(
                f"Empty operational section: {section}"
            )

    return sections


def split_large_section(
    content: str,
    max_chars: int,
) -> list[str]:

    if max_chars <= 0:

        raise ChunkingError(
            "Chunk size must be positive."
        )

    remaining = content.strip()
    parts = []

    while remaining:

        if len(remaining) <= max_chars:

            parts.append(remaining)
            break

        window = remaining[:max_chars]

        minimum_boundary = max_chars // 2

        cut = -1

        for separator in ("\n\n", "\n", " "):

            position = window.rfind(separator)

            if position >= minimum_boundary:

                cut = position
                break

        if cut <= 0:
            cut = max_chars

        part = remaining[:cut].strip()

        if not part:

            raise ChunkingError(
                "Unable to create non-empty chunk."
            )

        parts.append(part)

        remaining = remaining[cut:].lstrip()

    return parts


def build_embedding_text(
    document: RunbookDocument,
    section: str,
    content: str,
) -> str:

    metadata = document.metadata

    return (
        f"Runbook: {metadata.title}\n"
        f"Category: {metadata.category}\n"
        f"Incident type: {metadata.incident_type}\n"
        f"Section: {section}\n"
        f"Tags: {', '.join(metadata.tags)}\n\n"
        f"{content}"
    )


def chunk_document(
    document: RunbookDocument,
    settings: ChunkingSettings = chunking_settings,
) -> list[RunbookChunk]:

    chunks = []

    sections = split_sections(
        document.content
    )

    for section, body in sections:

        parts = split_large_section(
            body,
            settings.max_chunk_chars,
        )

        for index, content in enumerate(parts):

            embedding_text = build_embedding_text(
                document,
                section,
                content,
            )

            identity = (
                f"{document.metadata.id}|"
                f"{section}|{index}"
            )

            chunk_id = uuid5(
                CHUNK_NAMESPACE,
                identity,
            )

            content_hash = hashlib.sha256(
                embedding_text.encode("utf-8")
            ).hexdigest()

            chunks.append(
                RunbookChunk(
                    chunk_id=chunk_id,
                    metadata=document.metadata,
                    source=document.source,
                    section=section,
                    chunk_index=index,
                    content=content,
                    embedding_text=embedding_text,
                    document_hash=document.content_hash,
                    content_hash=content_hash,
                )
            )

    return chunks


def chunk_documents(
    documents: list[RunbookDocument],
    settings: ChunkingSettings = chunking_settings,
) -> list[RunbookChunk]:

    if not documents:

        raise ChunkingError(
            "No documents supplied for chunking."
        )

    chunks = []
    seen_ids = set()

    for document in sorted(
        documents,
        key=lambda item: item.metadata.id,
    ):

        for chunk in chunk_document(
            document,
            settings,
        ):

            if chunk.chunk_id in seen_ids:

                raise ChunkingError(
                    "Duplicate chunk identifier."
                )

            seen_ids.add(chunk.chunk_id)

            chunks.append(chunk)

    return chunks
